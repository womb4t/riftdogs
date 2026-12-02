#!/usr/bin/env python3
"""RIFTDOGS — an original space trading game. Python 3 + system SDL2/SDL2_ttf.
Run: python3 riftdogs.py   Test: python3 riftdogs.py --self-test
"""
import argparse
import ctypes as C
import json
import math
import os
from pathlib import Path
import random
import struct
import sys
import time
import threading
import urllib.error
import urllib.request
import urllib.parse
import uuid
import tempfile
import subprocess
import textwrap
from market import Market, demand_factor, quote_price
import economy
import examiner
import herbert
import licence
import names
import qr
import herbert_view
import morrow
import payments
import seal
import save_sync
import startup
import stations
import ships
import platforms
import cockpit
import secrets

VERSION = '0.20.7'
GAME_NAME = 'Riftdogs'   # the player-facing name; file, save and config names keep 'riftdogs' for now
HOSTILITY_COOLDOWN_SECONDS = 30*60
STATION_POLICE_CAPACITY = 6
# Career points needed for each commander rank: kills, trade profit and hyperspace jumps all count.
RANKS = [(0,'Newbie'),(50,'Greenhorn'),(250,'Operator'),(750,'Hand'),(2000,'Veteran'),(5000,'Ace'),(12000,'Vanguard'),(30000,'Legend')]
# Outstanding fines (cr) at which the wanted level reaches 1..5; each hostile station adds one more.
WANTED_FINES = [1,100,300,600,1000]
# Stray fire: the first few hits on a station bring a comms warning and a fine, not police.
STRAY_SHOT_LIMIT, STRAY_SHOT_FINE, STRAY_SHOT_RESET = 3, 50, 300
# Prison: one sentence day lasts one real hour and keeps passing while the game is closed.
PRISON_DAY_SECONDS, PRISON_MAX_DAYS, PRISON_BRIBE, PRISON_WORK_SECONDS = 3600, 7, 200, 1800
# Lawful stations patrol this radius (m): pirates do not attack inside it.
PATROL_RADIUS = 5000
# Fuel per metre of sub-light flight, per unit of ship mass.
THRUST_FUEL_PER_METRE = .00003
# Sub-light flight per jump: out past the mass lock, then in from the farthest arrival point.
LOCAL_TRIP_METRES = PATROL_RADIUS+PATROL_RADIUS+2000
# The sun's visible radius (m) and the altitude band above it where fitted scoops collect fuel.
SUN_RADIUS, SCOOP_ALTITUDE, SCOOP_SPEEDS = 220, 280, (10, 60)
TRADE_LOG_SIZE = 200
DOCK_ROLL_TOLERANCE = math.radians(14)
DOCK_SPEED_LIMIT = 25
AUTODOCK_CONE = math.radians(20)   # the autopilot flies out to the port's axis first beyond this
# Beyond AUTOPILOT_HANDOVER of the port the Autopilot flies to the port's approach point (that far out on its axis)
# at up to AUTOPILOT_CRUISE m/s, slowing to today's 70 m/s cap by the handover; inside, today's approach flies.
# At 120 m/s and today's 0.65 rad/s yaw the turning circle is about 185 m, well inside the 2.5 km left to the port.
AUTOPILOT_HANDOVER, AUTOPILOT_CRUISE = 2500, 120
AUTOPILOT_CLEARANCE_RANGE = 3500   # it radios for clearance from here in, so the 120 s lasts the approach
CHECK_FLIGHT_MANUAL = 'Examiner Varga: manual flight only during the check flight.'
AUTOPILOT_HOLD_OFF = 200   # refused near the port, it backs out to here (outside the 150 m no-clearance security zone)
AUTOPILOT_BACK_OFF_SPEED = 12   # m/s, straight out along the port's axis
AUTOPILOT_SHIP_CLEARANCE = 150     # metres it keeps from another ship or a rock (a collision is 52 m)
STATION_NUMBER_RANGE = 3000   # the station's number shows on the hull within this range (m)
# A dim gold box round the active port, the size 0.13 drew the slot (70 x 24 m), turned with the slot: a visual
# target within 1.5 km. Docking still needs the true 28 x 12 m slot.
STATION_SLOT = (0,0,0)   # the docking slot's opening: solid black, a shade under the canopy's
APPROACH_BOX, APPROACH_BOX_HALF, APPROACH_BOX_RANGE = (230,185,95), (35.,12.), 1500


def unit_vector(v, fallback=(0., 0., 1.)):
    length = math.sqrt(sum(c*c for c in v))
    return [c/length for c in v] if length > 1e-9 else list(fallback)
CRUISE_SECONDS_PER_LY = 45
PANEL_W = cockpit.CONTENT[2]   # the game's screens run the window's width under the top bar, to x 1188
W, H = 1200, 790
SPACE = (4,9,18)   # the colour of empty space; solid shapes are filled with it
BOX_W = PANEL_W-46    # a full-width box from x 35, as far in from the content's right edge (x 1165)
STATUS_PANEL_X = 35+BOX_W-265   # the market's SKIPPER STATUS column, under the top bar's credits block
STATUS_ROW = 32                 # its line spacing: 14 lines and the edited-save notice end above the buttons
# The Relay's news ticker runs along the bottom of every screen, cockpit included.
TICKER_Y, TICKER_H = 760, 30
TICKER_SPEED = 60     # pixels a second
TICKER_CHAR = 11      # approximate glyph width
TICKER_GAP = '   ·   '
TICKER_QUIET = 'THE RELAY: no news on the subnet.'
GOODS = ['Food', 'Textiles', 'Ore', 'Machinery', 'Medicine', 'Computers', 'Narcotics', 'Unlicensed Arms', 'Gold', 'Silver']
BASE = [8, 15, 24, 48, 65, 90, 150, 110, 260, 95]
ILLEGAL = (6, 7)
# Precious metals: scarce at stations, and found in the occasional rich asteroid.
METALS = (8, 9)
TECH = [5, 10, 4, 8, 3, 12, 2, 7]
# The starting kit. Fuel is kept in units inside the game and in saves; players read it in litres.
TANK = 8.0                  # a full tank, in units
LITRES_PER_UNIT = 2500      # so the tank shows as 20,000 L
POD_COUNT, POD_TONNES, EXTENDED_POD_TONNES = 4, 8, 10   # the hold is four cargo pods; Extended Cargo Pods enlarge them
BASE_HOLD, EXTENDED_HOLD = POD_COUNT*POD_TONNES, POD_COUNT*EXTENDED_POD_TONNES
START_MISSILES, MAX_MISSILES = 2, 6
MAX_MINES = 4
NUMBER_WORDS = ('zero','one','two','three','four','five','six','seven','eight','nine','ten')


def litres(units):
    """Fuel units as the player reads them: whole litres with thousands separators, e.g. '20,000 L'."""
    return f'{round(units*LITRES_PER_UNIT):,} L'


def kilolitres(units):
    """Fuel units in thousands of litres to one decimal place, for tight spots: '17.5k', '20k'."""
    text = f'{units*LITRES_PER_UNIT/1000:.1f}'
    return (text[:-2] if text.endswith('.0') else text)+'k'


def tank_text(fuel):
    """'17,500 / 20,000 L': fuel aboard of a full tank."""
    return f'{litres(fuel)[:-2]} / {litres(TANK)}'


def jump_range(fuel):
    """The furthest hyperspace jump this much fuel makes, in light years (hyperspace_cost turned round)."""
    return max(0., (fuel-.2)/1.2)


def tank_short(fuel):
    """'17.5k / 20k L': tank_text for the cockpit's ship panel and the market's status column."""
    return f'{kilolitres(fuel)} / {kilolitres(TANK)} L'


def fuel_per_kl(price):
    """A price per fuel unit as credits per 1,000 L, to one decimal: '1.2'."""
    return f'{price*1000/LITRES_PER_UNIT:.1f}'


def fuel_price_text(price):
    """A price per fuel unit as the player reads it, per 1,000 L to one decimal: '1.2 cr per 1,000 L'."""
    return f'{fuel_per_kl(price)} cr per 1,000 L'


def crates(n):
    """'1 crate', '32 crates': cargo as players read it. One crate is one tonne, the unit saves and the server keep."""
    return f'{n:,} crate' if n == 1 else f'{n:,} crates'


def hold_text(pilot):
    """'Hold 32 crates (4 × 8-crate pods)': the hold's size and the pods that make it up."""
    pod = EXTENDED_POD_TONNES if 'cargo' in pilot.equipment else POD_TONNES
    return f'Hold {crates(pilot.capacity)} ({POD_COUNT} × {pod}-crate pods)'


# key, label, cost, minimum technology, effect
EQUIPMENT = [
    ('missile', 'Autonomous Guidance Missile (AGM)', 45, 2, f'Single use; up to {NUMBER_WORDS[MAX_MISSILES]} aboard'),
    ('cargo', 'Extended Cargo Pods', 450, 2, f'Upgrades the {NUMBER_WORDS[POD_COUNT]} cargo pods from {POD_TONNES} to {EXTENDED_POD_TONNES} crates ({BASE_HOLD} → {EXTENDED_HOLD} crates)'),
    ('beam', 'Energy laser', 1150, 5, 'Faster combat laser'),
    ('scoops', 'External Collection System (ECS)', 480, 3, 'Scoop ore; skim the sun for fuel'),
    ('mining', 'Asteroid Energy Weapon', 700, 4, 'Cuts asteroids into ore'),
    ('docking', 'Autopilot', 1250, 7, 'D: flies you in and docks, from anywhere in a system'),
    ('energy', 'Shield generator', 1700, 6, 'Doubles shield regeneration'),
    ('military', 'High Energy Combat Weapon', 5200, 9, 'High damage, rapid fire'),
    ('mine', 'Proximity mine', 75, 4, 'L lays one; arms in 1.5s'),
    ('jammer', 'Signal jammer', 600, 3, 'Z disrupts targeting for 8s; 20s cooldown'),
    ('cloak', 'Phase cloak', 3000, 11, 'K toggles concealment; consumes fuel'),
    ('dsc', 'DSC comms console', 450, 3, 'Distress alerts with identity and position (Ctrl+5, Distress tab)'),
    ('rear', 'Rear laser mount', 600, 4, 'Includes a burst laser; in rear view (F), V swaps lasers'),
    ('lrscan', 'Long-range scanner', 900, 6, 'Ctrl+L: radar to 25 km; finds distress calls'),
]
RESALE = 0.5   # outfitters buy kit back at half its new price
LAWLESS = ('Lawless','Wartorn')
GOVERNMENTS = ('Lawless','Wartorn','Autocratic','Collective','League','Self Determined State','Corporation')

def short_government(name, room):
    """The government's name, or 'Self-Det. State' when the longest name will not fit in room characters."""
    return 'Self-Det. State' if len(name) > room else name
# The Newcomer Charter: new commanders (below Operator rank) earn a bonus on legal sales at these low-tech,
# well-policed worlds, and Charter patrols turn many pirates away there. It ends at Operator, nudging them on.
CHARTER_WORLDS = (0, 2, 3)        # Halvora, Meridel, Brennix
CHARTER_RANK = 250                # career points: Operator
CHARTER_SHARE, CHARTER_CAP = .5, 40   # bonus: half the profit on each tonne, at most 40 cr
SECURITY_GRACE = 20               # seconds near a station without clearance before police launch
CHARTER_ESCORT = .6               # chance a Charter patrol turns a pirate away in Charter space
# Crymto exchanges, by government: (% fee Crymto -> credits, % fee credits -> Crymto, compliance checks as a
# share of the world's customs search). Lawless ports launder quietly; lawful ones charge more and check.
EXCHANGE_TERMS = {'Lawless':(20,10,0.), 'Wartorn':(20,10,0.), 'Autocratic':(30,10,.25), 'Collective':(30,10,.25),
                  'League':(30,10,.25), 'Self Determined State':(40,10,.5), 'Corporation':(40,10,.5)}
COMPLIANCE_SEIZE = 50    # % of the Crymto being exchanged that a compliance check freezes
COMPLIANCE_FINE = 10     # % of it added to your fines
LASER_NAMES = {'pulse': 'Burst laser', 'beam': 'Energy laser', 'military': 'High Energy Combat Weapon', 'mining': 'Asteroid Energy Weapon'}
# Capitals for the cockpit strip, where the long names would not fit.
LASER_STRIP = {'pulse': 'BURST LASER', 'beam': 'ENERGY LASER', 'military': 'HE COMBAT WEAPON', 'mining': 'ASTEROID WEAPON'}
LASERS = {'pulse': (0.30, 1), 'beam': (0.14, 1), 'military': (0.12, 2), 'mining': (0.65, 1)}
# Full strength of NPC ships; the first half of it is shields, the rest hull.
ENEMY_STRENGTH = {'pirate': 6, 'police': 10}
MISSILE_SPEED = 1200
# Fees a pilot can ask a disabled ship for restarting its drive (one unit, 2,500 L, of your fuel).
HAIL_ASKS = (50, 120, 250)
# Ship systems that start failing below these hull levels (%), worse the lower it goes.
DAMAGE_FAULTS = {'scanner': 60, 'guidance': 50, 'bearing': 45, 'laser': 30}
FAULT_LABELS = {'scanner': 'SCANNER FAULT', 'guidance': 'GUIDANCE OFFLINE', 'bearing': 'BEARING OFFLINE', 'laser': 'LASER MALFUNCTIONING'}
GUIDANCE_DOWN = {   # why Y guidance is offline: the message when Y is pressed (or guidance drops out)
    'damage': 'GUIDANCE OFFLINE: damage. Fly by hand; station repairs fix it.',
    'wear': 'GUIDANCE OFFLINE: service overdue. Fly by hand.',
    'flare': 'GUIDANCE OFFLINE: solar flare. Fly by hand.'}
UP, DOWN, LEFT, RIGHT = 1073741906, 1073741905, 1073741904, 1073741903
F11, TAB = 1073741892, 9

# ---------- the keyboard map ----------
# The number row opens a screen from anywhere and does nothing else; letters are actions on the
# current screen, named for what they do; Ctrl+letter is for rarer flight controls. The game's
# handlers still speak the older keys, so each screen's letters are translated to them here (only
# for the keyboard: on-screen buttons send their actions directly). None retires an old key.
# Numbered left to right along the top bar; 0 is home. Feedback is Ctrl+0 (and Menu, 4).
SCREENS = {0: 'Home', 1: 'Nav', 2: 'VMS', 3: 'Money', 4: 'Menu', 5: 'Comms', 6: 'Logs', 7: 'Cargo', 8: 'Engineering', 9: 'Help'}
RETIRED = {ord('x'): None, ord('g'): None, ord('-'): None}   # screens that moved to the number row
SCREEN_LETTERS = {
    'flight': {ord('d'): ord('c'), ord('r'): ord('7'), ord('f'): ord('4'), ord('l'): ord('b'), ord('j'): ord('z'),
               TAB: ord('5'), ord('c'): None, ord('b'): None, ord('z'): None, ord('p'): None, ord('a'): None,
               ord('i'): None},
    'money': {ord('b'): ord('1'), ord('x'): ord('2'), ord('r'): ord('3'), ord('f'): ord('4'), ord('j'): ord('5'), ord('t'): ord('6')},
    'jobs': {ord('a'): ord('1'), ord('b'): ord('2'), ord('c'): ord('3')},
    'hail': {ord('a'): ord('1'), ord('b'): ord('2'), ord('c'): ord('3'), ord('y'): ord('4'), ord('p'): ord('5')},
    'market': {ord('p'): None}, 'outfit': {ord('p'): None},
}
SCREEN_LETTERS['cruise'] = SCREEN_LETTERS['flight']
FLIGHT_CTRL = {ord('p'): ord('p'), ord('s'): ord('d'), ord('r'): ord('a'), ord('u'): ord('j'),
               ord('f'): ord('i'), ord('g'): ord('y'), ord('e'): ord('6')}
ANY_CTRL = {ord('n'): ord('-'), ord('m'): ord('3')}   # quick note; full screen (the Pixelbook has no F11)
# While these are showing, the number row waits: they need an answer first.
# The top bar on every screen, left to right, labelled with its number-row keys: (x, width, label, key). Each
# button does what its key does; 0 Home is a key only.
TOP_BAR = tuple(cockpit.top_bar())
# The modes that light each key's button (5 COMMS also lights while the comms panel is open).
TOP_BAR_LIT = {1: ('map','planet_profile'), 2: ('vms','outfit','engineering','licence'), 3: ('money','bank','jobs','exchange'),
               4: ('menu',), 5: ('comms',), 6: ('trades',), 7: ('cargo',), 8: ('engineering',), 9: ('help',)}
BACK_BUTTON = (cockpit.CONTENT[0]+cockpit.CONTENT[2]-84, cockpit.CONTENT[1]+6, 84)   # x, y, w: the content's top-right
# The Trade Dog Licence screen (VMS, then D): the card on the left, the document behind it on the right.
LICENCE_CARD = (35, 92, 560, 370)   # x, y, w, h
LICENCE_CREAM, LICENCE_NAVY, STA_BLUE = (238, 226, 198), (24, 36, 64), (127, 167, 198)
LICENCE_ORANGE, LICENCE_RED = (222, 128, 44), (178, 52, 38)
LICENCE_QR_MODULE = 4               # pixels a QR module; the quiet zone is 4 modules
LICENCE_QR_AT = (LICENCE_CARD[0]+15, LICENCE_CARD[1]+100)   # the QR square's top-left (quiet zone included)
LICENCE_DOC_X = 620                 # the document column, to the content's right edge (x 1165)
HOLD_SCREENS = ('hyperspace', 'dead', 'prison', 'intro', 'hail', 'distress', 'departure', 'trade_deal')
GREEN, GOLD, RED = (68, 227, 182), (255, 206, 113), (255, 112, 100)
# The cockpit's panels: background, border, headings, quiet text and the canopy's struts.
PANEL_FILL, PANEL_EDGE, CREAM, DIM, STRUT = (5, 16, 27), (45, 105, 115), (255, 242, 222), (135, 175, 185), (29, 59, 68)
COCKPIT_MODES = ('flight', 'cruise', 'hyperspace')   # the modes drawn in the cockpit
# The middle screen's keys: [ the previous page, ] the next, \ the lit page (backtick is the menu's).
MIDDLE_KEYS = {ord('['): -1, ord(']'): 1, ord('\\'): 0}
# The radar's centre: contacts sit within 85 px across and 53 px up and down of it.
RADAR_CX, RADAR_CY = cockpit.RADAR[0]+cockpit.RADAR[2]//2, cockpit.RADAR[1]+97
MESSAGE_ROW = 17        # the message line's second row sits this far under the first, above the ticker
COCKPIT_STRIP_X = 600   # in the cockpit a live comms strip takes the status line's right part, from here on
# The mouse flight controls (x, y, w, h): over the canopy's lower half, clear of the side panels.
# Wide and low: under the crosshair and above the canopy's guidance and docking readout rows.
CONTROLS_PANEL = (cockpit.VIEW_CENTRE[0]-285, cockpit.VIEW_CENTRE[1]+24, 570, 136)
TOP_SPEED = 180         # an empty hold's top speed: the SPD gauge's full scale
SHORT_GOODS = ('Food', 'Text', 'Ore', 'Mach', 'Med', 'Comp', 'Narc', 'Arms', 'Gold', 'Silv')   # the HOLD box's names
# The communicator docked: 5 opens a side panel over the market's status panel. In flight and cruise it is the
# middle screen's Comms page instead (see cockpit.MiddleScreen).
COMMS_PANEL = (790, 70, 300, 680)    # x, y, w, h
COMMS_PANEL_MODES = ('market',)
COMMS_PAGE_MODES = ('flight', 'cruise')            # where 5 selects the middle screen's Comms page
COMMS_STRIP_MODES = COMMS_PANEL_MODES+COMMS_PAGE_MODES   # where the comms strip shows
HERBERT_CARD_SECONDS = 20   # how long a called answer (or his farewell) stays on the flight card
COMMS_PANEL_LINES = 14               # the latest messages it shows
COMMS_WRAP = 25                      # characters a panel row holds
# Quick replies on the panel: (button, what is sent to the panel's channel).
COMMS_QUICK = (('Affirmative','Affirmative, over.'), ('Negative','Negative, over.'),
               ('Say again','Say again, over.'), ('On my way','On my way, over.'))
# The full comms page (Ctrl+5): its tabs and the log's filters.
COMMS_TABS = {1: '1 Log', 2: '2 Contacts', 3: '3 Distress', 4: '4 Missions', 5: '5 Info', 6: '6 ////'}
COMMS_FILTERS = ('All', 'Ch16', 'Direct', 'Distress+Urgency', 'Unread', 'Contact')
# The panel's priority (P, or click it), in the order P steps through, with what the TO line shows.
COMMS_PRIORITIES = (('routine','ROUTINE'), ('safety','SÉCURITÉ'), ('urgency','PAN-PAN'), ('distress','MAYDAY'))
COMMS_HAIL_RANGE = 1500.             # metres: flying pilots this close may offer numbers (the server checks too)
COMMS_PAGE_WRAP = 88                 # characters a page log row holds
STRIP_Y = 737
PIRATE_TAUNTS = ('Cut your drive and dump your hold. Nobody needs to get hurt.',
                 'Nice cargo. Shame about the pilot.',
                 'You are a long way from the patrol, trader.',
                 'Heave to, or we take it off your wreck.')                        # the line above the ticker for direct, distress and urgency messages
DIRECT_COLOR = (140, 185, 255)


def comms_max_text():
    import comms
    return comms.MAX_TEXT


def comms_number(text):
    """True for a ship number, RD- and four digits."""
    import comms
    return type(text) is str and bool(comms.NUMBER_RE.fullmatch(text))
WANTED_COLOR, SURPLUS_COLOR = (240, 150, 70), (110, 170, 240)  # station stock the economy wants or has too much of
SYSTEMS = [
    ('Halvora', 'Agricultural', 0.15, 0.40), ('Corvant', 'Industrial', 0.40, 0.20),
    ('Meridel', 'Agricultural', 0.34, 0.64), ('Brennix', 'Industrial', 0.60, 0.46),
    ('Skarrow', 'Frontier', 0.76, 0.76), ('Velmora', 'Industrial', 0.72, 0.16),
    ('Duskholt', 'Frontier', 0.14, 0.84), ('Ambrell', 'Agricultural', 0.90, 0.43)]
# Earlier releases used other names; saved waypoints and courses are renamed on load.
RENAMED_SYSTEMS = {'Lave':'Halvora','Zaonce':'Corvant','Diso':'Meridel','Leesti':'Brennix','Riedquat':'Skarrow','Tionisla':'Velmora','Orerve':'Duskholt','Reorte':'Ambrell'}
PROFILES = [
    ('Autocratic', 4.2, 6400), ('Corporation', 5.8, 9100),
    ('Self Determined State', 3.1, 5800), ('League', 4.9, 7600),
    ('Lawless', 1.2, 11500), ('Self Determined State', 6.4, 12800),
    ('Wartorn', 0.8, 4200), ('Collective', 3.6, 8100)]

SAVE = platforms.data_home() / 'riftdogs' / 'save.json'
# Bug reports and suggestions wait here, one file each, until an online session sends them.
FEEDBACK_OUTBOX = SAVE.parent / 'feedback-outbox'
# Settings that belong to this computer, not the pilot (so not in the save): next to connection.json.
PREFS_FILE = startup.config_path().with_name('prefs.json')


# The cockpit alarm: one simple, calm chirp (from Hz, to Hz, seconds), a soft steady note (Kenton, 2026-11-29).
ALARM_CHIRP = [(1320,1320,.08)]
ALARM_EVERY = 1.6
NOTICE_LAUNCH_WINDOW = 60   # seconds after launch when a message from Riftdogs may pop up anywhere; after that, only docked
FEEDBACK_KEEPS_FLYING = ('flight','cruise','hyperspace','departure')   # screens that keep moving behind Ctrl+0
ICON_SHIP = 76     # the cockpit ship icon's size: it fits its box at any turn
MINE_BLAST = 190   # metres a mine's blast reaches, whether it goes off by itself or a laser sets it off   # seconds between chirps while the alarm sounds


def load_prefs():
    """This computer's settings; a missing or damaged file gives the defaults."""
    prefs = {'alarm_sound': True}
    try:
        saved = json.loads(PREFS_FILE.read_text())
        if isinstance(saved.get('alarm_sound'),bool): prefs['alarm_sound'] = saved['alarm_sound']
    except (OSError,ValueError,AttributeError): pass
    return prefs


def save_prefs(prefs):
    try: save_sync.atomic(PREFS_FILE,json.dumps(prefs,sort_keys=True).encode())
    except OSError: pass


def static_price(system, good):
    """A station's price before supply and demand: economy, government and local quirks."""
    rng = random.Random(system * 97 + good * 13)
    economy = SYSTEMS[system][1]
    factor = (0.65 if good < 3 else 1.25) if economy == 'Agricultural' else (1.3 if good < 3 else 0.7)
    if economy == 'Frontier':
        factor = 1.0
    if good in METALS: factor = {'Industrial': 1.15, 'Agricultural': .95, 'Frontier': .9}[economy]
    if good in ILLEGAL:
        # Contraband prices reflect supply and demand rather than a flat bonus.
        demand = {6: {'Industrial': .65, 'Agricultural': 1.65, 'Frontier': 1.40},
                  7: {'Industrial': .65, 'Agricultural': 1.65, 'Frontier': 1.60}}
        factor = demand[good][economy]
        government = PROFILES[system][0]
        if good == 7 and government in ('Lawless','Wartorn'): factor *= 1.10
        if good == 6 and government == 'Corporation': factor *= 1.05
    return BASE[good] * factor * rng.uniform(0.9, 1.1)


# Station stock the prices respond to: the game points this at the live market (shared online).
STOCK = None
CALM = None   # (calm stock, stock seen with it) from the last market snapshot; see stock_level
# The Galactic Council's view (tax, rate, police, beacons, decrees, price adjustments, contraband premiums), from the
# shared market's snapshot or the offline market. None (an older server) keeps today's prices.
VIEW = None
DEAL_PAUSE = 10   # seconds without pressing B or S that end a deal (the price is held until then)

# The money ledger behind Money / Reports: signed credits per category, per day, plus play time, trips and deaths.
LEDGER_MONEY = ('trade','bounty','jobs','running','fines','rescue','destroyed','herbert')   # make up net earnings
LEDGER_KEYS = LEDGER_MONEY+('contraband','equipment','seconds','trips','deaths')
LEDGER_DAYS = 60
REPORT_MIN_COMMANDERS = 3     # averages are only shown when this many commanders played in the period
REPORT_MIN_SECONDS = 600      # a commander counts towards an average after 10 minutes of play in the period


def ledger_day(t=None):
    return time.strftime('%Y-%m-%d',time.localtime(time.time() if t is None else t))


def valid_ledger(ledger):
    def bucket(b): return isinstance(b,dict) and all(k in LEDGER_KEYS and type(v) in (int,float) and math.isfinite(v) for k,v in b.items())
    if not isinstance(ledger,dict) or set(ledger) != {'days','total'} or not bucket(ledger['total']) or not isinstance(ledger['days'],dict): return False
    if len(ledger['days']) > LEDGER_DAYS: return False
    for day,b in ledger['days'].items():
        if type(day) is not str or len(day) != 10 or not bucket(b): return False
        try: time.strptime(day,'%Y-%m-%d')
        except ValueError: return False
    return True


def ledger_period(ledger, period, today=None):
    """Summed ledger for 'today', 'week' (the last 7 days) or 'all'."""
    if not isinstance(ledger,dict): return {}
    if period == 'all': return dict(ledger.get('total',{}))
    today = today or ledger_day()
    first = today if period == 'today' else time.strftime('%Y-%m-%d',time.localtime(time.mktime(time.strptime(today,'%Y-%m-%d'))-6*86400+3600))
    out = {}
    for day,bucket in ledger.get('days',{}).items():
        if first <= day <= today:
            for key,value in bucket.items(): out[key] = out.get(key,0)+value
    return out


def ledger_metrics(bucket):
    """Rates used to compare commanders: everything per hour played, trading also per trip."""
    hours = bucket.get('seconds',0)/3600
    net = sum(bucket.get(k,0) for k in LEDGER_MONEY)
    earned = net-bucket.get('herbert',0)   # his one-off take is in net earnings, not in the rate a pilot earns at
    losses = -sum(bucket.get(k,0) for k in ('fines','rescue','destroyed'))
    per_hour = (lambda v: v/hours) if hours >= .05 else (lambda v: None)
    trips = bucket.get('trips',0)
    return dict(hours=hours,net=net,losses=losses,net_hr=per_hour(earned),trade_hr=per_hour(bucket.get('trade',0)),
                loss_hr=per_hour(losses),trade_trip=bucket.get('trade',0)/trips if trips else None,
                deaths_hr=per_hour(bucket.get('deaths',0)))


def report_averages(ledgers, today=None):
    """Average rates across commanders for each period; None where too few commanders played.
    Only these averages leave the server, never one commander's figures."""
    out = {}
    for period in ('today','week','all'):
        rows = [ledger_metrics(ledger_period(l,period,today)) for l in ledgers]
        rows = [r for r in rows if r['hours']*3600 >= REPORT_MIN_SECONDS]
        if len(rows) < REPORT_MIN_COMMANDERS: out[period] = dict(commanders=len(rows),average=None); continue
        average = {}
        for key in ('net_hr','trade_hr','loss_hr','trade_trip','deaths_hr'):
            values = [r[key] for r in rows if r[key] is not None]
            average[key] = round(sum(values)/len(values),2) if values else None
        out[period] = dict(commanders=len(rows),average=average)
    return out


def report_verdict(bucket, average=None):
    """How the commander is doing, in at most three short sentences."""
    m = ledger_metrics(bucket)
    if m['hours'] < .05: return ['Not enough play this period yet.']
    lines = []
    income = sum(max(0,bucket.get(k,0)) for k in ('trade','bounty','jobs'))
    worst = min(('destroyed','fines','rescue'),key=lambda k: bucket.get(k,0))
    if m['losses'] > 0 and m['losses'] >= .3*max(1,income):
        lost = -bucket.get(worst,0)
        lines.append({'destroyed':f'Losing your ship cost {lost:,.0f} cr. Bank spare credits before launch; avoid fights with a full hold.',
                      'fines':f'Fines and seizures cost {lost:,.0f} cr. Mind customs and police with contraband.',
                      'rescue':f'Rescue fees cost {lost:,.0f} cr. Carry fuel; service the hull.'}[worst])
    if m['trade_trip'] is not None and bucket.get('trips',0) >= 2 and m['trade_trip'] < 150:
        lines.append(f'Your trading makes {m["trade_trip"]:,.0f} cr a trip. Higher value goods such as Computers, Medicine and Machinery earn far more per crate.')
    avg = (average or {}).get('net_hr')
    if avg is not None and m['net_hr'] is not None:
        if avg > 0 and m['net_hr'] >= avg*1.1: lines.append(f'You earn {m["net_hr"]:,.0f} cr an hour, {round((m["net_hr"]/avg-1)*100)}% more than the average skipper.')
        elif m['net_hr'] < avg*.9:
            mine = f'You earn {m["net_hr"]:,.0f} cr an hour' if m['net_hr'] >= 0 else f'You are losing {-m["net_hr"]:,.0f} cr an hour'
            lines.append(f'{mine}; the average skipper earns {avg:,.0f} cr.')
        else: lines.append(f'You earn {m["net_hr"]:,.0f} cr an hour, about average.')
    elif not lines: lines.append(f'Steady: {m["net_hr"]:+,.0f} cr an hour after costs and losses.' if m['net_hr'] is not None else 'Steady progress.')
    return lines[:3]


def view_from(snapshot):
    """The Council's view in a market snapshot, or None when the market has no Council."""
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get('council'), dict): return None
    prices = snapshot.get('prices') if isinstance(snapshot.get('prices'), dict) else {}
    return dict(snapshot['council'], adjust=prices.get('adjust'), contraband=prices.get('contraband'), depth=prices.get('depth'), tally=snapshot.get('tally'))


def stock_level(system, good):
    """The stock prices are quoted on: the market's calm level (it lags bots and station economies, see
    market.PRICE_LAG) moved by this commander's own trades since the last snapshot."""
    if STOCK is None: return None
    if CALM:
        calm, seen = CALM
        return max(0., calm[system][good]+STOCK[system][good]-seen[system][good])
    return STOCK[system][good]


def take_calm(snap):
    """Remember a snapshot's calm stock and the stock it came with (own trades are the difference later)."""
    global CALM
    calm = snap.get('calm') if isinstance(snap, dict) else None
    good = type(calm) is list and len(calm) == len(snap['stock']) and all(type(r) is list and len(r) == len(GOODS) and all(type(n) in (int,float) for n in r) for r in calm)
    CALM = ([row[:] for row in calm],[row[:] for row in snap['stock']]) if good else None


def price(system, good, stock=None):
    """Scarce goods cost more and gluts sell cheap; see market.demand_factor. stock: as if the station held this much."""
    depth = VIEW['depth'][system] if VIEW and VIEW.get('depth') else 1   # busy worlds hold deeper stock (as on the server)
    level = stock if stock is not None else stock_level(system, good)
    factor = demand_factor(level,NORMAL_STOCK[system][good]*depth) if level is not None else 1
    if VIEW and VIEW.get('adjust') and good not in ILLEGAL:   # the living economy: priced from what the world makes and uses
        return round(BASE[good]*quirk(system, good)*VIEW['adjust'][system][good]*factor)
    return round(static_price(system, good) * factor)


def distance(a, b):
    return math.hypot(SYSTEMS[a][2] - SYSTEMS[b][2], SYSTEMS[a][3] - SYSTEMS[b][3]) * 10


def quote(system, good, buy=True, stock=None):
    """Player buy price includes a spread (and the station's trade tax); selling immediately costs money.
    stock: price as if the station held this much."""
    base = price(system, good, stock)
    tax = VIEW['tax'][system] if VIEW else 0.
    if good in ILLEGAL and VIEW and VIEW.get('contraband'):
        premium, loss = VIEW['contraband'][system][ILLEGAL.index(good)]
        smuggled = quote_price(base, tax, False, premium, loss)
        # The premium pays for bringing contraband in past customs, so the street price here carries it too:
        # buying in the same dock always costs more than the dock pays, and only a cargo run makes money.
        if buy: return max(quote_price(base, tax, True), smuggled+max(1, math.ceil(base*.08)))
        return smuggled
    return quote_price(base, tax, buy)


def initial_stock():
    return [[random.Random(i * 113 + j).randint(*((1, 6) if j in METALS else (12, 35))) for j in range(len(GOODS))] for i in range(8)]


NORMAL_STOCK = initial_stock()


def trader_travel_time(source, dest):
    """Seconds a bot trader takes between stations: launch, cruise out, jump, cruise in."""
    return 50 + 10*galactic_distance(coordinates(source), coordinates(dest))


# What each station's economy needs to know: what it makes, who governs it and how many people live there.
ECONOMY_PROFILES = [dict(economy=SYSTEMS[i][1], government=PROFILES[i][0], population=PROFILES[i][1]) for i in range(8)]


def quirk(system, good):
    """A station's own +/-10% on a good's base price (the last step of static_price)."""
    return random.Random(system * 97 + good * 13).uniform(0.9, 1.1)


def jump_fuel(position, dest, beacons=(), source=None):
    """Hyperspace fuel from `position` to system `dest`. A beacon at the destination, or at the system the jump
    starts from (`source`, None in deep space), saves council.BEACON_SAVING."""
    import council
    cost = hyperspace_cost(galactic_distance(position, coordinates(dest)))
    return cost*(1-council.BEACON_SAVING) if dest in beacons or (source is not None and source in beacons) else cost


def systems_in_range(system, beacons=()):
    """Worlds a full tank reaches from `system`, with any hyperspace beacons."""
    here = coordinates(system)
    return [j for j in range(len(SYSTEMS)) if j != system and jump_fuel(here, j, beacons, source=system) <= FUEL_CAPACITY]


def new_market(state=None, seed=None):
    """The shared market with the living economy and the Galactic Council (economy.py, council.py)."""
    import council
    market = Market(NORMAL_STOCK, static_price, trader_travel_time, state, seed=seed, profiles=ECONOMY_PROFILES)
    market.in_range = systems_in_range
    market.names = [s[0] for s in SYSTEMS]
    market.reach = lambda beacons: market.range.update({i: systems_in_range(i, beacons) for i in range(len(SYSTEMS))})
    market.range = {}
    market.reach(market.state.get('council', {}).get('beacons', []))
    if economy.ADAPTIVE:
        market.adaptive_base = lambda system, good: BASE[good]*quirk(system, good)
        market.contraband = ILLEGAL
        market.contraband_risk = lambda system: council.contraband_risk(market, system)
        names = [s[0] for s in SYSTEMS]
        market.council = lambda m, now: council.review(m, now, m.range, ILLEGAL, names, GOODS)
    return market


def fuel_price(system):
    """Credits per fuel unit, 2 to 5: refining and demand make fuel dearer in some systems.
    Kept to about a fifth of a typical early trip's profit (0.10.1: it was 7-14 and ate three quarters)."""
    return round(2 + random.Random(system * 31).uniform(0, 3))


def random_asteroid(position):
    # Most rocks hold ore; rare rich ones hold silver or gold and take more cutting.
    roll = random.random()
    good,health = (8,5) if roll < .08 else (9,4) if roll < .25 else (2,3)
    return list(position)+[health,good]


def coordinates(system):
    return [round(SYSTEMS[system][2]*10,2), round(SYSTEMS[system][3]*10,2)]


def valid_coordinates(position):
    return isinstance(position,list) and len(position) == 2 and all(type(n) in (int,float) and math.isfinite(n) and 0 <= n <= 10 for n in position)


def galactic_distance(a,b):
    return math.hypot(a[0]-b[0],a[1]-b[1])


FUEL_CAPACITY = TANK   # the jump range a full tank reaches
START_CREDITS = 400   # a new pilot's wallet: enough to fill most of the starter hold with mid-priced goods
# Solar flares black out deep-space comms (remote price feeds, the commander relay) for minutes at a time.
# The schedule comes from the clock, so every copy of the game sees the same flare at the same moment.
FLARE_WINDOW = 45*60       # seconds; each window may hold one flare
FLARE_CHANCE = .35         # about one flare every two hours
FLARE_MINUTES = (4,10)
STATIC_GLYPHS = '#%&@?!<>/\\|*=~'
# Rock damage per hit and ore left to scoop: precise mining cuts keep it all, stronger lasers vaporise more.
ROCK_CUTS = {'mining': (1, (3,)), 'pulse': (1, (2,)), 'beam': (1, (2,)), 'military': (2, (0, 1))}
# Each system's near-station rock field: cut rocks regrow one by one, not on every launch.
ROCK_FIELD = 3
ROCK_REGROW = 30*60   # seconds before a cut rock is replaced
SCOOP_SECONDS = 2.    # time to draw one tonne of ore or a canister into the hold
SCOOP_RANGE = 260
FRAGMENT_KEEP = 20000   # loose ore and canisters stay put until this far (m) from the ship
# A pirate on your tail makes a firing pass after this long, overshooting into your sights;
# braking hard (speed at or below PIRATE_BRAKE) makes it overshoot at once.
PIRATE_PASS = 8.
PIRATE_BRAKE = 10
PIRATE_HOLD = (250., -150.)   # how close it sits ahead of / behind you
# Bot traders buy where a commodity is cheap and sell where it is dear, moving station stock around the galaxy.
# (The trades themselves run in market.py, shared on the server; these are the ships you see.)
# Disabled ships: not on every flight. Like a marine DSC radio, their distress alert carries an
# identity, the nature of distress and a position, and repeats until someone acknowledges it.
DISTRESS_CHANCE = .35          # chance a flight has a ship in distress somewhere in the system
DISTRESS_DELAY = (60, 400)     # seconds after launch before it calls
DISTRESS_RANGE = (3500, 8000)  # metres from you: go and find it
DSC_REPEAT = 60                # an unacknowledged alert repeats this often
DSC_NATURES = {'fire': (240, 420), 'hull breach': (240, 420), 'life support failure': (300, 540),
               'drive failure': (420, 720), 'undesignated': (360, 600)}  # seconds before the crew is lost
SCANNER_RANGE = 2500
LONG_RANGE = 25000   # the long-range scanner's radar radius (m)
MAX_TRAFFIC = 4                # trader ships visible at once
TRADER_DEPART_SECONDS = 22     # a launching trader flies clear this long, then jumps out
TRADER_INBOUND_SECONDS = 45    # an arriving trader jumps in this long before it docks
TRADER_SPEED, TRADER_HULL = 70, 6
STEER_MIN_SPEED = 2.           # m/s: a ship moving slower than this keeps its heading


def solar_flare(now=None):
    """Seconds of comms blackout left at `now` (0 when space weather is clear)."""
    now = time.time() if now is None else now
    window = int(now//FLARE_WINDOW)
    rng = random.Random(f'solar-flare-{window}')
    if rng.random() >= FLARE_CHANCE: return 0.
    duration = rng.uniform(*FLARE_MINUTES)*60
    start = window*FLARE_WINDOW + rng.uniform(0,FLARE_WINDOW-duration)
    return start+duration-now if start <= now < start+duration else 0.


def static(width):
    return ''.join(random.choice(STATIC_GLYPHS) for _ in range(width))


def hyperspace_cost(distance):
    return round(distance*1.2 + .2, 3) if distance > .001 else 0


SETTLEMENT_LIMIT = 10**9   # cr or t: no single settlement moves more than this
# A tonne's settlement value: its highest static station price in any system. An overflow_credits settlement
# pays it for tonnes that don't fit.
CARGO_VALUE = [max(static_price(system,good) for system in range(len(SYSTEMS))) for good in range(len(GOODS))]


def settlement_clamp(pilot, change):
    """The concrete deltas a settlement `change` (dict(credits=int, bank=int, cargo=[int per good])) makes to
    this pilot: credits and bank stop at 0, cargo removed stops at what the hold and storage bays hold, and
    cargo added stops at the hold's free capacity. ValueError for a malformed change.
    With change['overflow_credits'] true (goods being returned), added tonnes that don't fit
    are paid as credits instead, at int(round(tonnes * CARGO_VALUE[good])) per good, so nothing is lost.
    The result is always plain dict(credits, bank, cargo): re-clamping it (the client's mirror) gives it back.
    The server and the client both clamp with this, so the same state gives the same result."""
    if type(change) is not dict: raise ValueError('Invalid settlement')
    def amount(value):
        if type(value) is not int or abs(value) > SETTLEMENT_LIMIT: raise ValueError('Invalid settlement amount')
        return value
    credits,bank = amount(change.get('credits',0)),amount(change.get('bank',0))
    tonnes = change.get('cargo',[0]*len(GOODS))
    if type(tonnes) is not list or len(tonnes) != len(GOODS): raise ValueError('Invalid settlement cargo')
    tonnes = [amount(t) for t in tonnes]
    credits = max(credits,-int(pilot.credits))
    bank = max(bank,-int(pilot.bank_balance))
    overflow = change.get('overflow_credits',False)
    if type(overflow) is not bool: raise ValueError('Invalid settlement overflow')
    free = max(0,pilot.capacity-sum(pilot.cargo))
    applied = []
    for good,delta in enumerate(tonnes):
        if delta < 0: delta = max(delta,-(pilot.cargo[good]+sum(bay['cargo'][good] for bay in pilot.storage)))
        elif delta > 0:
            fits = min(delta,free)
            if overflow: credits += int(round((delta-fits)*CARGO_VALUE[good]))
            delta = fits
            free -= delta
        applied.append(delta)
    return dict(credits=credits,bank=bank,cargo=applied)


def apply_settlement(pilot, applied, ledger, now=None):
    """Make a settled change to the pilot, exactly as the server made it to the stored save (Store.settle):
    credits and bank move, cargo removed comes from the hold first and then the storage bays in system order
    (each taking its share of what was paid), and one statement line records the money moved (credits plus
    bank) as 'in' or 'out' under `ledger`, at `now`. Returns the deltas made (re-clamped, so a pilot that
    differs from the server's copy still ends valid)."""
    applied = settlement_clamp(pilot,applied)
    pilot.credits += applied['credits']
    pilot.bank_balance += applied['bank']
    for good,delta in enumerate(applied['cargo']):
        if delta > 0: pilot.add_cargo(good,delta)
        elif delta < 0:
            left = -delta
            take = min(left,pilot.cargo[good])
            pilot.remove_cargo(good,take)
            left -= take
            for bay in pilot.storage:
                if not left: break
                take = min(left,bay['cargo'][good])
                if not take: continue
                share = bay['paid'][good] if take == bay['cargo'][good] else bay['paid'][good]*take//bay['cargo'][good]
                bay['cargo'][good] -= take
                bay['paid'][good] = 0 if bay['cargo'][good] == 0 else bay['paid'][good]-share
                left -= take
    money = applied['credits']+applied['bank']
    if money: pilot.log_money('in' if money > 0 else 'out',ledger,abs(money),when=now)
    return applied


EDITED_NOTICE = 'This save was edited outside the game.'


class Pilot:
    def __init__(self):
        self.credits = START_CREDITS
        self.crymto = 0
        self.redeemed_credit_codes = []
        self.notes = ""
        self.station_police_remaining = [STATION_POLICE_CAPACITY]*len(SYSTEMS)
        self.station_police_defeated = [0]*len(SYSTEMS)
        self.cargo = [0] * len(GOODS)
        self.system = 0
        self.fuel = TANK
        self.hull = 100
        self.kills = 0
        self.name = ''
        self.trade_profit = 0
        self.cargo_paid = [0] * len(GOODS)
        self.jumps = 0
        self.equipment = []
        self.missiles = START_MISSILES
        self.laser = 'pulse'
        self.rear_laser = 'pulse'  # laser on the rear mount, when one is fitted
        self.stock = initial_stock()
        self.mines = 0
        self.fine = 0
        self.position = coordinates(0)
        self.deep_space = False
        self.waypoint = None
        self.commander_id = uuid.uuid4().hex
        self.maintenance = 0.
        self.flights_since_service = 0
        self.engineering_level = self.engineering_failures = 0
        self.engineering_ready_at = 0.
        self.workshop_xp = 0
        self.dock_job = None
        self.job_boards = [dict(refresh_at=0.,used=[0,0,0]) for _ in SYSTEMS]
        self.bank_balance = 0
        self.storage = [dict(owned=False,rented_until=0.,cargo=[0]*len(GOODS),paid=[0]*len(GOODS)) for _ in SYSTEMS]
        self.prison = None
        self.intro_seen = False
        self.licence = licence.new_record()   # the Trade Dog Licence logbook (licence.py)
        self.herbert = herbert.new_state()   # the old hauler's progress (herbert.py); saves without it never get his call
        self.edited = False   # set when an offline save's seal was broken; stays set (see seal.py)
        self.trade_log = []
        self.ledger = dict(days={},total={})
        self.rocks_cut = [[] for _ in SYSTEMS]  # when rocks near each station were cut (epoch seconds)

    def book(self, kind, amount=1):
        """Record money (signed credits), play seconds, a trip or a death in today's and the all-time ledger."""
        if not amount: return
        amount = round(amount,2) if kind == 'seconds' or type(amount) is float else amount
        days = self.ledger['days']
        for bucket in (days.setdefault(ledger_day(),{}),self.ledger['total']):
            bucket[kind] = round(bucket.get(kind,0)+amount,2)
        for day in sorted(days)[:-LEDGER_DAYS]: del days[day]

    @property
    def charter(self):
        """A new commander protected and paid by the Newcomer Charter here."""
        return self.career_points < CHARTER_RANK and not self.deep_space and self.system in CHARTER_WORLDS

    @property
    def career_points(self):
        return self.kills*25 + self.trade_profit//10 + self.jumps*5

    @property
    def rank(self):
        return [name for points,name in RANKS if self.career_points >= points][-1]

    @property
    def next_rank(self):
        return next(((points,name) for points,name in RANKS if self.career_points < points),None)

    @property
    def capacity(self):
        return EXTENDED_HOLD if 'cargo' in self.equipment else BASE_HOLD

    def trade(self, good, buy, clean_deal=False, use_crymto=False, value=None):
        if value is None: value = quote(self.system, good, buy)
        if clean_deal and not buy and good in ILLEGAL: value = value*85//100
        stock = self.stock[self.system]
        if buy:
            if stock[good] <= 0: return 'Station has no stock.'
            if sum(self.cargo) >= self.capacity: return 'Cargo hold full.'
            dirty = min(self.crymto,value) if good in ILLEGAL or self.crymto_accepted else 0
            if self.credits < value-dirty: return 'Insufficient funds.' if self.crymto_accepted or good in ILLEGAL else 'Insufficient funds (Lawless and Wartorn ports take Crymto for anything; contraband takes it anywhere).'
            self.crymto -= dirty
            self.credits -= value-dirty
            if self.cargo[good] == 0: self.cargo_paid[good] = 0
            self.cargo_paid[good] += value
            self.cargo[good] += 1
            stock[good] -= 1
            self.log_trade('buy',good,value,'CYM' if dirty == value else 'cr')
        else:
            if self.cargo[good] <= 0: return 'None aboard to sell.'
            bonus = 0
            if good not in ILLEGAL and self.charter:
                bonus = max(0,min(CHARTER_CAP,int((value-self.cargo_paid[good]//self.cargo[good])*CHARTER_SHARE)))
                value += bonus
            rank = self.rank
            if good in ILLEGAL and not clean_deal: self.crymto += value
            else: self.credits += value
            basis = self.cargo_paid[good]//self.cargo[good]
            self.trade_profit += max(0,value-basis)
            self.log_trade('sell',good,value,'CYM' if good in ILLEGAL and not clean_deal else 'cr',value-basis)
            self.book('contraband' if good in ILLEGAL and not clean_deal else 'trade',value-basis)
            self.cargo_paid[good] = 0 if self.cargo[good] == 1 else self.cargo_paid[good]-basis
            self.cargo[good] -= 1
            stock[good] += 1
        unit = ('Crymto' if dirty == value else 'Crymto / credits' if dirty else 'cr') if buy else ('Crymto' if good in ILLEGAL and not clean_deal else 'cr')
        result = f'{"Bought" if buy else "Sold"} 1 crate {GOODS[good]} for {value} {unit}.'
        if not buy and bonus: result += f' Includes {bonus} cr Newcomer Charter bonus.'
        if not buy and rank != self.rank and self.rank == dict(RANKS)[CHARTER_RANK]:
            result = 'Promoted to Operator: the Newcomer Charter ends. Corvant and Velmora pay most for high tech.'
        return result

    def add_cargo(self, good, n=1, paid=0):
        """Cargo arriving any way but a purchase (scooped, salvaged, paid as a fee) costs nothing unless paid says so."""
        if self.cargo[good] == 0: self.cargo_paid[good] = 0
        self.cargo[good] += n
        self.cargo_paid[good] += paid

    def remove_cargo(self, good, n=1):
        """Cargo leaving without a sale takes its share of what was paid with it, so later sales are not charged for it.
        Returns that share."""
        n = max(0,min(n,self.cargo[good]))
        if n == 0: return 0
        share = self.cargo_paid[good] if n == self.cargo[good] else self.cargo_paid[good]*n//self.cargo[good]
        self.cargo[good] -= n
        self.cargo_paid[good] = 0 if self.cargo[good] == 0 else self.cargo_paid[good]-share
        return share

    def clear_cargo(self, goods=None):
        """Empties the hold (or these goods) and returns what had been paid for it."""
        return sum(self.remove_cargo(good,self.cargo[good]) for good in (range(len(GOODS)) if goods is None else goods))

    def log_money(self, side, what, amount, unit='cr', when=None):
        """Any other money in or out (kit, fuel, repairs, fines, jobs, bounties, the exchange...), for the statement.
        `when` (epoch seconds) defaults to now; a settlement passes the server's time so both copies match."""
        amount = int(round(amount))
        if amount <= 0: return
        balance = self.crymto if unit == 'CYM' else self.credits
        self.trade_log.append(dict(time=time.time() if when is None else when,system=self.system,side=side,what=str(what)[:15],price=amount,unit=unit,profit=0,balance=int(balance)))
        del self.trade_log[:-TRADE_LOG_SIZE]

    def log_paid(self, what, cost, dirty):
        """A payment made with spend(): the Crymto part and the credit part each get a line."""
        if dirty: self.log_money('out',what,dirty,'CYM')
        self.log_money('out',what,cost-(dirty or 0))

    def earn(self, amount, what, kind):
        self.credits += amount
        self.book(kind,amount)
        self.log_money('in',what,amount)

    def log_trade(self, side, good, price, unit, profit=0):
        balance = self.crymto if unit == 'CYM' else self.credits
        self.trade_log.append(dict(time=time.time(),system=self.system,side=side,good=good,price=price,unit=unit,profit=profit,balance=int(balance)))
        del self.trade_log[:-TRADE_LOG_SIZE]

    def buy_equipment(self, index):
        key, label, cost, tech, _ = EQUIPMENT[index]
        if TECH[self.system] < tech: return f'Outfitting unavailable: {label} requires mech level {tech}; {SYSTEMS[self.system][0]} is mech level {TECH[self.system]}.'
        if key in self.equipment: return 'Already installed.'
        if key == 'mine' and self.mines >= MAX_MINES: return f'Mine rack full ({MAX_MINES}).'
        if key == 'missile' and self.missiles >= MAX_MISSILES: return f'Missile rack full ({MAX_MISSILES}).'
        dirty = self.spend(cost,label)
        if dirty is None: return 'Insufficient credits.'
        self.book('equipment',-cost)
        if key == 'missile': self.missiles += 1
        elif key == 'mine': self.mines += 1
        else: self.equipment.append(key)
        if key in LASERS:
            self.laser = key
            if 'rear' in self.equipment: return label+' fitted at the front. In rear view (F), V moves it to the rear.'
            return label+' fitted. Burst laser kept: V switches.'+self.paid_note(dirty)
        return label + ' fitted.'+self.paid_note(dirty)

    @property
    def crymto_accepted(self):
        """Lawless and Wartorn ports take Crymto for anything, as good as credits."""
        return not self.deep_space and PROFILES[self.system][0] in LAWLESS

    def funds(self):
        return self.credits+(self.crymto if self.crymto_accepted else 0)

    def spend(self, cost, what=None):
        """Pays cost: Crymto first where it is accepted (it is worth less than credits anywhere else), then credits.
        Returns the Crymto used, or None when funds are short (nothing is taken). `what` names it in the statement."""
        dirty = min(self.crymto,cost) if self.crymto_accepted else 0
        if self.credits < cost-dirty: return None
        self.crymto -= dirty
        self.credits -= cost-dirty
        if what: self.log_paid(what,cost,dirty)
        return dirty

    @staticmethod
    def paid_note(dirty):
        return f' Paid {dirty} in Crymto.' if dirty else ''

    def resale_value(self, index):
        return int(EQUIPMENT[index][2]*RESALE)

    def sell_equipment(self, index):
        """Outfitters buy kit back at half price. The built-in burst laser is not for sale."""
        key, label, cost, tech, _ = EQUIPMENT[index]
        value = self.resale_value(index)
        if key in ('missile','mine'):
            if (self.missiles if key == 'missile' else self.mines) <= 0: return 'No AGMs aboard to sell.' if key == 'missile' else f'No {label.lower()}s aboard to sell.'
            if key == 'missile': self.missiles -= 1
            else: self.mines -= 1
        else:
            if key not in self.equipment: return f'{label} is not fitted.'
            if key == 'cargo' and sum(self.cargo) > BASE_HOLD: return f'Unload to {crates(BASE_HOLD)} or fewer before removing the extended cargo pods ({crates(sum(self.cargo))} aboard).'
            self.equipment.remove(key)
            if self.laser == key: self.laser = 'pulse'
            if key == 'rear' or self.rear_laser == key: self.rear_laser = 'pulse'
        self.earn(value,'Sold '+label,'equipment')
        extra = ' Front mount: burst laser.' if key in LASERS and self.laser == 'pulse' else ''
        return f'{label} sold for {value} cr.{extra}'

    @property
    def mass_factor(self):
        return 1 + sum(self.cargo) * 0.025

    def fuel_cost(self):
        return math.ceil(round(TANK - self.fuel, 3) * fuel_price(self.system))

    def sell_fuel(self):
        # Stations buy fuel back at three quarters of their price, so sun-skimmed fuel can be sold. One unit at a time.
        if self.fuel < 1: return f'Less than {litres(1)} of fuel aboard to sell.'
        value = fuel_price(self.system)*3//4
        self.fuel = round(self.fuel-1,5)
        self.earn(value,'Fuel sold','running')
        return f'Sold {litres(1)} of fuel for {value} cr. Tank {tank_text(self.fuel)}.'

    def refuel(self):
        cost = self.fuel_cost()
        if self.funds() >= cost:
            dirty = self.spend(cost,'Fuel')
            self.book('running',-cost)
            self.fuel = TANK
            return f'Fuel purchased: {cost} cr. Tank full ({litres(TANK)}).'+self.paid_note(dirty)
        # A short wallet still buys whole units, so a broke pilot can always limp to the next job.
        price = fuel_price(self.system)
        units = min(int(TANK-self.fuel),int(self.funds())//price)
        if units <= 0: return f'Fuel: {fuel_price_text(price)}, sold by the {litres(1)}. Sell cargo or take a station job.'
        self.spend(units*price,'Fuel')
        self.book('running',-units*price)
        self.fuel = round(self.fuel+units,5)
        return f'Bought {litres(units)} of fuel for {units*price} cr (all you can afford). Tank {tank_text(self.fuel)}.'

    def departure_wear(self):
        return 1+sum(self.cargo)*.025

    def service_cost(self):
        return math.ceil((100-self.hull)*.35+self.maintenance*.25)

    def repair(self):
        cost = self.service_cost()
        dirty = self.spend(cost,'Service')
        if dirty is None: return f'Repairs cost {cost} cr.'
        self.book('running',-cost)
        self.hull = 100
        self.maintenance = 0.
        self.flights_since_service = 0
        return f'Serviced: {cost} cr. Fuel is separate (F).'+self.paid_note(dirty)

    def save(self):
        SAVE.parent.mkdir(parents=True, exist_ok=True)
        temp = SAVE.with_suffix('.tmp')
        temp.write_text(json.dumps(vars(self)), encoding='utf-8')
        temp.replace(SAVE)

    def load(self):
        try:
            data = json.loads(SAVE.read_text(encoding='utf-8'))
            if not isinstance(data, dict) or not {'credits','cargo','system','fuel','hull','kills'} <= data.keys():
                raise ValueError('Invalid save structure')
            candidate = Pilot()
            # New fields keep their defaults when loading an original save.
            for key in vars(candidate):
                if key in data: setattr(candidate, key, data[key])
            if 'position' not in data: candidate.position = coordinates(candidate.system)
            if 'herbert' not in data: candidate.herbert = herbert.retired_state()   # an existing commander
            if 'licence' not in data: candidate.licence = licence.new_record()
            if isinstance(candidate.waypoint,dict) and candidate.waypoint.get('name') in RENAMED_SYSTEMS:
                candidate.waypoint['name'] = RENAMED_SYSTEMS[candidate.waypoint['name']]
            candidate.add_new_commodities()
            if seal.verify(data) is False: candidate.edited = True   # loads anyway; never cleared
            candidate.validate()
            self.__dict__.update(vars(candidate))
            if 'commander_id' not in data:
                try: self.save()
                except OSError: pass
            return True
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return False

    def add_new_commodities(self):
        # Saves from before new commodities were added get empty slots for them.
        def pad(row, filler): return row+filler[len(row):] if isinstance(row,list) and len(row) in (6,8) else row
        self.cargo = pad(self.cargo,[0]*len(GOODS))
        self.cargo_paid = pad(self.cargo_paid,[0]*len(GOODS))
        if isinstance(self.stock,list):
            self.stock = [pad(row,initial_stock()[i]) if i < 8 else row for i,row in enumerate(self.stock)]
        if isinstance(self.storage,list):
            for bay in self.storage:
                if isinstance(bay,dict):
                    bay['cargo'] = pad(bay.get('cargo'),[0]*len(GOODS))
                    bay['paid'] = pad(bay.get('paid',[0]*len(GOODS)),[0]*len(GOODS))
        # Older versions kept what was paid for cargo that was lost, stored or seized; empty holds owe nothing.
        if isinstance(self.cargo,list) and isinstance(self.cargo_paid,list) and len(self.cargo) == len(self.cargo_paid):
            self.cargo_paid = [0 if n == 0 else paid for n,paid in zip(self.cargo,self.cargo_paid)]

    def validate(self):
        def integer(n): return type(n) is int and n >= 0
        if not isinstance(self.station_police_remaining,list) or len(self.station_police_remaining) != len(SYSTEMS) or not all(integer(n) and n <= STATION_POLICE_CAPACITY for n in self.station_police_remaining): raise ValueError('police reserve')
        if not isinstance(self.station_police_defeated,list) or len(self.station_police_defeated) != len(SYSTEMS) or not all(integer(n) and n <= STATION_POLICE_CAPACITY for n in self.station_police_defeated): raise ValueError('police defeats')
        if type(self.notes) is not str or len(self.notes)>4000: raise ValueError('notes')
        if type(self.name) is not str or len(self.name)>24 or not all(c.isprintable() for c in self.name): raise ValueError('name')
        if not integer(self.trade_profit) or not integer(self.jumps): raise ValueError('career')
        if type(self.intro_seen) is not bool: raise ValueError('introduction')
        if type(self.edited) is not bool: raise ValueError('edited flag')
        if not herbert.valid_state(self.herbert): self.herbert = herbert.retired_state()
        self.licence = licence.without_name_switch(self.licence) if licence.valid_record(self.licence) else licence.new_record()
        if not valid_ledger(self.ledger): raise ValueError('ledger')
        if not isinstance(self.trade_log,list) or len(self.trade_log) > TRADE_LOG_SIZE: raise ValueError('trade log')
        for entry in self.trade_log:
            if not isinstance(entry,dict) or entry.get('side') not in ('buy','sell','in','out'): raise ValueError('trade entry')
            if entry['side'] in ('in','out'):
                if type(entry.get('what')) is not str or len(entry['what']) > 15: raise ValueError('trade entry')
            elif not integer(entry.get('good')) or entry['good'] >= len(GOODS): raise ValueError('trade entry')
            if not integer(entry.get('system')) or entry['system'] >= len(SYSTEMS) or not integer(entry.get('price')) or type(entry.get('profit',0)) is not int: raise ValueError('trade entry')
            if entry.get('unit') not in ('cr','CYM') or type(entry.get('time')) not in (int,float) or not math.isfinite(entry['time']): raise ValueError('trade entry')
            if 'balance' in entry and type(entry['balance']) is not int: raise ValueError('trade entry')
        if self.prison is not None:
            j = self.prison
            if not isinstance(j,dict) or not integer(j.get('system')) or j['system'] >= len(SYSTEMS): raise ValueError('prison')
            if not integer(j.get('days')) or not 1 <= j['days'] <= PRISON_MAX_DAYS: raise ValueError('sentence')
            for key in ('start','release_at'):
                if type(j.get(key)) not in (int,float) or not math.isfinite(j[key]) or j[key] < 0: raise ValueError('sentence time')
            if any(type(j.get(key)) is not int or j[key] < -1 for key in ('bribe_day','work_day')): raise ValueError('prison actions')
        if not isinstance(self.cargo_paid,list) or len(self.cargo_paid) != len(GOODS) or not all(integer(n) for n in self.cargo_paid): raise ValueError('cargo basis')
        if not isinstance(self.redeemed_credit_codes,list) or len(self.redeemed_credit_codes)>100 or any(type(code) is not str or len(code)>80 for code in self.redeemed_credit_codes) or len(set(self.redeemed_credit_codes)) != len(self.redeemed_credit_codes): raise ValueError('credit codes')
        if not integer(self.crymto): raise ValueError('Crymto balance')
        if not isinstance(self.rocks_cut,list) or len(self.rocks_cut) != len(SYSTEMS): raise ValueError('rock fields')
        for cuts in self.rocks_cut:
            if not isinstance(cuts,list) or len(cuts) > ROCK_FIELD or any(type(t) not in (int,float) or not math.isfinite(t) for t in cuts): raise ValueError('rock field')
        if not integer(self.workshop_xp): raise ValueError('workshop experience')
        if not isinstance(self.job_boards,list) or len(self.job_boards) != len(SYSTEMS): raise ValueError('job boards')
        for board in self.job_boards:
            if not isinstance(board,dict) or type(board.get('refresh_at')) not in (int,float) or not math.isfinite(board['refresh_at']) or board['refresh_at'] < 0: raise ValueError('job refresh')
            if not isinstance(board.get('used'),list) or len(board['used']) != 3 or not all(integer(n) and n <= 3 for n in board['used']): raise ValueError('job limits')
        if self.dock_job is not None:
            j = self.dock_job
            if not isinstance(j,dict) or j.get('kind') not in (0,1,2): raise ValueError('job')
            if not all(integer(j.get(k)) for k in ('step','correct','answer')) or not 0 <= j['correct'] <= j['step'] <= 5 or j['answer'] > 2: raise ValueError('job progress')
            if type(j.get('elapsed')) not in (int,float) or not math.isfinite(j['elapsed']) or not 0 <= j['elapsed'] <= 90: raise ValueError('job time')
            if type(j.get('prompt')) is not str or len(j['prompt']) > 160 or not isinstance(j.get('choices'),list) or len(j['choices']) != 3 or any(type(v) is not str or len(v)>60 for v in j['choices']): raise ValueError('job task')
        if not integer(self.system) or self.system >= 8: raise ValueError('system')
        if not isinstance(self.equipment, list) or any(type(k) is not str for k in self.equipment): raise ValueError('equipment')
        allowed = {e[0] for e in EQUIPMENT if e[0] not in ('missile','mine')}
        if len(set(self.equipment)) != len(self.equipment) or not set(self.equipment) <= allowed: raise ValueError('equipment')
        if not isinstance(self.cargo, list) or len(self.cargo) != len(GOODS) or not all(integer(n) for n in self.cargo): raise ValueError('cargo')
        if sum(self.cargo) > self.capacity: raise ValueError('capacity')
        if type(self.commander_id) is not str or len(self.commander_id) != 32 or any(c not in '0123456789abcdef' for c in self.commander_id): raise ValueError('commander')
        for key in ('maintenance','engineering_ready_at'):
            value = getattr(self,key)
            if type(value) not in (int,float) or not math.isfinite(value) or value < 0: raise ValueError(key)
        if type(self.bank_balance) not in (int,float) or not math.isfinite(self.bank_balance) or self.bank_balance < 0: raise ValueError('bank')
        if not isinstance(self.storage,list) or len(self.storage) != len(SYSTEMS): raise ValueError('storage')
        for bay in self.storage:
            if not isinstance(bay,dict) or type(bay.get('owned')) is not bool: raise ValueError('bay')
            until = bay.get('rented_until')
            if type(until) not in (int,float) or not math.isfinite(until) or until < 0: raise ValueError('rent')
            cargo = bay.get('cargo')
            if not isinstance(cargo,list) or len(cargo) != len(GOODS) or not all(integer(n) for n in cargo) or sum(cargo)>100: raise ValueError('stored cargo')
            paid = bay.setdefault('paid',[0]*len(GOODS))
            if not isinstance(paid,list) or len(paid) != len(GOODS) or not all(integer(n) for n in paid): raise ValueError('stored cargo basis')
        if self.maintenance > 100 or not integer(self.flights_since_service): raise ValueError('maintenance')
        if not integer(self.engineering_level) or self.engineering_level > 5 or not integer(self.engineering_failures) or self.engineering_failures > 20: raise ValueError('engineering')
        if not integer(self.mines) or self.mines > MAX_MINES or not integer(self.fine): raise ValueError('mines/fine')
        if type(self.deep_space) is not bool: raise ValueError('location')
        if not valid_coordinates(self.position): raise ValueError('position')
        if self.waypoint is not None:
            w = self.waypoint
            if not isinstance(w,dict) or not valid_coordinates(w.get('position')): raise ValueError('waypoint')
            if type(w.get('name')) is not str or len(w['name']) > 60: raise ValueError('name')
            if w.get('system') is not None and (not integer(w['system']) or w['system'] >= 8): raise ValueError('system')
        if not integer(self.missiles) or self.missiles > MAX_MISSILES or not integer(self.kills): raise ValueError('missiles/kills')
        for key in ('credits', 'fuel', 'hull'):
            n = getattr(self, key)
            if type(n) not in (int, float) or not math.isfinite(n) or n < 0: raise ValueError(key)
        if self.fuel > TANK or self.hull > 100: raise ValueError('ship')
        if self.laser not in LASERS or (self.laser != 'pulse' and self.laser not in self.equipment): raise ValueError('laser')
        if self.rear_laser not in LASERS or (self.rear_laser != 'pulse' and self.rear_laser not in self.equipment): raise ValueError('rear laser')
        if not isinstance(self.stock, list) or len(self.stock) != 8: raise ValueError('stock')
        for row in self.stock:
            if not isinstance(row, list) or len(row) != len(GOODS) or not all(integer(n) for n in row): raise ValueError('stock')


def find_sdl_library(name):
    return platforms.sdl_library(name)


def bind(lib, name, restype, args):
    f = getattr(lib, name)
    f.restype, f.argtypes = restype, args
    return f


class SDL_Vertex(C.Structure):
    _fields_ = [('position',C.c_float*2),('color',C.c_uint8*4),('tex_coord',C.c_float*2)]


_VERTEX = struct.Struct('ff4s8x')   # an SDL_Vertex's bytes, as ctypes lays it out
assert _VERTEX.size == C.sizeof(SDL_Vertex)


class Display:
    def __init__(self):
        self.sdl = C.CDLL(find_sdl_library('SDL2'))
        self.ttf = C.CDLL(find_sdl_library('SDL2_ttf'))
        ptr, i = C.c_void_p, C.c_int
        self.init = bind(self.sdl, 'SDL_Init', i, [C.c_uint32])
        self.quit = bind(self.sdl, 'SDL_Quit', None, [])
        self.window = bind(self.sdl, 'SDL_CreateWindow', ptr, [C.c_char_p, i, i, i, i, C.c_uint32])
        self.renderer = bind(self.sdl, 'SDL_CreateRenderer', ptr, [ptr, i, C.c_uint32])
        set_colour = bind(self.sdl, 'SDL_SetRenderDrawColor', i, [ptr, C.c_uint8, C.c_uint8, C.c_uint8, C.c_uint8])
        def color(*args):   # anyone setting the draw colour: line no longer knows what it is
            self.ink = None
            return set_colour(*args)
        self.color, self.ink = color, None
        self.clear = bind(self.sdl, 'SDL_RenderClear', i, [ptr])
        self.present = bind(self.sdl, 'SDL_RenderPresent', None, [ptr])
        self.drawline = bind(self.sdl, 'SDL_RenderDrawLine', i, [ptr, i, i, i, i])
        self.poll = bind(self.sdl, 'SDL_PollEvent', i, [ptr])
        self.texture = bind(self.sdl, 'SDL_CreateTextureFromSurface', ptr, [ptr, ptr])
        self.copy = bind(self.sdl, 'SDL_RenderCopy', i, [ptr, ptr, ptr, ptr])
        self.free = bind(self.sdl, 'SDL_FreeSurface', None, [ptr])
        self.destroy = bind(self.sdl, 'SDL_DestroyTexture', None, [ptr])
        self.fill_rect = bind(self.sdl,'SDL_RenderFillRect',i,[ptr,ptr])
        try: self.geometry = bind(self.sdl,'SDL_RenderGeometry',i,[ptr,ptr,C.POINTER(SDL_Vertex),i,ptr,i])
        except AttributeError: self.geometry = None   # SDL older than 2.0.18: polygons are filled in rows
        self.query = bind(self.sdl, 'SDL_QueryTexture', i, [ptr, ptr, ptr, C.POINTER(i), C.POINTER(i)])
        bind(self.ttf, 'TTF_Init', i, [])()
        self.openfont = bind(self.ttf, 'TTF_OpenFont', ptr, [C.c_char_p, i])
        class Color(C.Structure):
            _fields_ = [('r', C.c_uint8), ('g', C.c_uint8), ('b', C.c_uint8), ('a', C.c_uint8)]
        self.Color = Color
        self.rendertext = bind(self.ttf, 'TTF_RenderUTF8_Blended', ptr, [ptr, C.c_char_p, Color])
        error = bind(self.sdl, 'SDL_GetError', C.c_char_p, [])
        def why(): return (error() or b'').decode('utf-8', 'replace') or 'no reason given'
        if self.init(32) != 0:
            raise RuntimeError(f'SDL could not open the display: {why()}')
        bind(self.sdl, 'SDL_SetHint', C.c_int, [C.c_char_p, C.c_char_p])(b'SDL_VIDEO_X11_WMCLASS', b'riftdogs')
        self.win = self.window(GAME_NAME.encode(), 0x2FFF0000, 0x2FFF0000, W, H, 0x2024)
        if not self.win:
            raise RuntimeError(f'Could not create game window: {why()}')
        self.r = self.renderer(self.win, -1, 2) or self.renderer(self.win, -1, 0)
        if not self.r:
            raise RuntimeError(f'Could not draw in the game window: {why()}')
        bind(self.sdl, 'SDL_RenderSetLogicalSize', C.c_int, [ptr, i, i])(self.r, W, H)
        bind(self.sdl,'SDL_StartTextInput',None,[])()
        self.fullscreen = bind(self.sdl, 'SDL_SetWindowFullscreen', i, [ptr, C.c_uint32])
        self.is_fullscreen = False
        # A frame of wireframe ships draws over a thousand lines, so this Display's line is a closure making line's
        # two SDL calls without argtypes (ctypes passes plain ints fastest that way, the renderer as a ready-made
        # pointer), and skipping the colour when it is still the last line's. A Display made without __init__, as
        # in the tests, keeps the plain method.
        renderer = C.c_void_p(self.r)
        raw_colour,raw_line = self.sdl['SDL_SetRenderDrawColor'],self.sdl['SDL_RenderDrawLine']
        def line(x1, y1, x2, y2, color=(68, 227, 182)):
            if color != self.ink:
                raw_colour(renderer, *color, 255)
                self.ink = color if type(color) is tuple else None   # a list could change under us
            raw_line(renderer, int(x1), int(y1), int(x2), int(y2))
        self.line = line
        if self.geometry: self.fast_geometry = renderer,self.sdl['SDL_RenderGeometry']   # polygon's, likewise
        fontpath = platforms.find_font()
        if not fontpath:
            raise RuntimeError('A monospace font is required. Install DejaVu Sans Mono.')
        self.font = self.openfont(fontpath.encode(), 18)
        if not self.font:
            raise RuntimeError('Could not load font.')
        self.cache = {}

    def line(self, x1, y1, x2, y2, color=(68, 227, 182)):
        self.color(self.r, *color, 255)
        self.drawline(self.r, int(x1), int(y1), int(x2), int(y2))

    def beep(self, tones):
        """Queue tones: (hz, seconds) is a square wave (hz 0 is a rest); (from_hz, to_hz, seconds) a soft sine sweep,
        a chirp, that fades in and out. Best effort: no sound device, no sound."""
        try:
            if not hasattr(self,'audio'):
                self.audio = 0
                class Spec(C.Structure):
                    _fields_ = [('freq',C.c_int),('format',C.c_uint16),('channels',C.c_uint8),('silence',C.c_uint8),
                                ('samples',C.c_uint16),('padding',C.c_uint16),('size',C.c_uint32),('callback',C.c_void_p),('userdata',C.c_void_p)]
                if bind(self.sdl,'SDL_InitSubSystem',C.c_int,[C.c_uint32])(0x10) != 0: return
                want,have = Spec(22050,0x8010,1,0,1024,0,0,None,None),Spec()
                self.audio = bind(self.sdl,'SDL_OpenAudioDevice',C.c_uint32,[C.c_char_p,C.c_int,C.c_void_p,C.c_void_p,C.c_int])(None,0,C.byref(want),C.byref(have),0)
                if self.audio: bind(self.sdl,'SDL_PauseAudioDevice',None,[C.c_uint32,C.c_int])(self.audio,0)
            if not self.audio: return
            import array
            samples = array.array('h')
            for tone in tones:
                if len(tone) == 3:   # a chirp: the pitch slides from one note to the other
                    start,end,seconds = tone
                    n,phase = max(1,int(22050*seconds)),0.
                    for i in range(n):
                        phase += 2*math.pi*(start+(end-start)*i/n)/22050
                        fade = min(1,i/(n*.25),(n-i)/(n*.5))
                        samples.append(int(2600*fade*math.sin(phase)))
                    continue
                hz,seconds = tone
                period = max(2,int(22050/hz)) if hz else 0
                samples.extend((3000 if period and (i%period) < period//2 else -3000 if period else 0) for i in range(int(22050*seconds)))
            data = samples.tobytes()
            bind(self.sdl,'SDL_QueueAudio',C.c_int,[C.c_uint32,C.c_char_p,C.c_uint32])(self.audio,data,len(data))
        except (OSError,AttributeError):
            self.audio = 0

    def fill(self,x,y,w,h,color):
        self.color(self.r,*color,255)
        rect = (C.c_int*4)(int(x),int(y),int(w),int(h))
        self.fill_rect(self.r,rect)

    def polygon(self, points, color, centre=None):
        """Fill the polygon with these screen points, in order: a triangle fan from centre if given (an outline
        star-shaped round it), else from the first point (convex)."""
        n = len(points)
        if self.geometry:
            if centre is not None: corners = [v for i in range(n) for v in (centre,points[i],points[(i+1)%n])]
            else: corners = [v for i in range(1,n-1) for v in (points[0],points[i],points[i+1])]
            # SDL_Vertex records packed in one go: position, the colour's bytes, tex_coord left zero.
            rgba,pack = bytes((*color,255)),_VERTEX.pack
            vertices = (SDL_Vertex*len(corners)).from_buffer_copy(b''.join([pack(x,y,rgba) for x,y in corners]))
            fast = self.__dict__.get('fast_geometry')
            if fast is None: self.geometry(self.r,None,vertices,len(corners),None,0)
            else: fast[1](fast[0],None,vertices,len(corners),None,0)
            return
        # No SDL_RenderGeometry: even-odd rows through the outline's edges.
        top = max(0,math.ceil(min(y for _,y in points)-.5))
        bottom = min(H,math.ceil(max(y for _,y in points)-.5))
        for y in range(top,bottom):
            at = y+.5
            crossings = sorted(x1+(at-y1)*(x2-x1)/(y2-y1) for (x1,y1),(x2,y2) in zip(points,points[1:]+points[:1])
                               if y1 != y2 and min(y1,y2) <= at < max(y1,y2))
            for a,b in zip(crossings[::2],crossings[1::2]):
                x0,x1 = max(0,round(a)),min(W,round(b))
                if x1 > x0: self.fill(x0,y,x1-x0,1,color)

    def rect(self, x, y, w, h, color=(68, 227, 182)):
        for a,b,c,d in [(x,y,x+w,y), (x+w,y,x+w,y+h), (x+w,y+h,x,y+h), (x,y+h,x,y)]:
            self.line(a,b,c,d,color)

    def clip(self, rect):
        """Limit drawing to rect (x, y, w, h); None draws everywhere again."""
        set_clip = bind(self.sdl,'SDL_RenderSetClipRect',C.c_int,[C.c_void_p,C.c_void_p])
        set_clip(self.r,(C.c_int*4)(*map(int,rect)) if rect else None)

    def text(self, x, y, text, color=(160, 225, 213)):
        self.big_text(x,y,text,color,1)

    def big_text(self, x, y, text, color=(160, 225, 213), scale=2):
        """Text drawn scale times its size (the one font, stretched: the licence card's large lettering)."""
        key = (str(text), color)
        if key not in self.cache:
            if len(self.cache) > 500:
                for t, _, _ in self.cache.values():
                    self.destroy(t)
                self.cache.clear()
            surf = self.rendertext(self.font, str(text).encode(), self.Color(*color, 255))
            if not surf:
                return
            tex = self.texture(self.r, surf)
            self.free(surf)
            w,h = C.c_int(),C.c_int()
            self.query(tex,None,None,C.byref(w),C.byref(h))
            self.cache[key] = tex,w.value,h.value
        tex,w,h = self.cache[key]
        rect = (C.c_int * 4)(int(x),int(y),w*scale,h*scale)
        self.copy(self.r,tex,None,rect)

    def clipboard_text(self):
        pointer = bind(self.sdl,'SDL_GetClipboardText',C.c_void_p,[])()
        if not pointer: return ''
        try: return C.string_at(pointer).decode('utf-8',errors='replace')
        finally: bind(self.sdl,'SDL_free',None,[C.c_void_p])(pointer)

    def set_clipboard(self, text):
        result = bind(self.sdl,'SDL_SetClipboardText',C.c_int,[C.c_char_p])(text.encode('utf-8'))
        if result < 0: raise RuntimeError('Clipboard is unavailable.')

    set_clipboard_text = set_clipboard

    def events(self):
        event = (C.c_uint64 * 7)()
        while self.poll(C.byref(event)):
            raw = bytes(event)
            typ = int.from_bytes(raw[:4], sys.byteorder)
            if typ == 256:
                yield 'quit',0
            elif typ == 512 and raw[12] == 13:
                yield 'blur', 0
            elif typ in (1025,1026) and raw[16] == 1:
                x = int.from_bytes(raw[20:24],sys.byteorder,signed=True)
                y = int.from_bytes(raw[24:28],sys.byteorder,signed=True)
                # SDL_RenderSetLogicalSize already scales mouse events into
                # game coordinates. Converting again breaks scaled windows.
                yield 'click' if typ == 1025 else 'mouse_up',(x,y)
            elif typ == 771:
                yield 'text',raw[12:44].split(b'\0',1)[0].decode('utf-8',errors='replace')
            elif typ in (768,769):
                key = int.from_bytes(raw[20:24], sys.byteorder, signed=True)
                modifiers = int.from_bytes(raw[24:26],sys.byteorder)
                if typ == 768 and raw[13] == 0 and modifiers & 0x00c0 and key in (ord('a'),ord('c'),ord('v'),ord('x')):
                    yield 'clipboard',{ord('a'):'select_all',ord('c'):'copy',ord('v'):'paste',ord('x'):'cut'}[key]
                elif typ == 769 or raw[13] == 0:
                    yield ('ctrl' if modifiers & 0x00c0 else 'down') if typ == 768 else 'up', key


class UpdateNotice:
    """Best-effort daily release check. Failure never prevents offline play."""
    def __init__(self):
        self.latest = None
        self.checked = False

    @staticmethod
    def newer(version):
        try:
            parts = tuple(int(v) for v in version.removeprefix('v').split('.'))
            return len(parts) == 3 and parts > tuple(map(int,VERSION.split('.')))
        except (ValueError,AttributeError): return False

    REPOS = ('womb4t/riftdogs',)

    @staticmethod
    def fetch_latest():
        for repo in UpdateNotice.REPOS:
            try:
                req = urllib.request.Request(f'https://api.github.com/repos/{repo}/releases/latest',headers={'User-Agent':f'Riftdogs/{VERSION}','Accept':'application/vnd.github+json'})
                with urllib.request.urlopen(req,timeout=2) as response:
                    return json.loads(response.read(65536)).get('tag_name')
            except urllib.error.HTTPError as error:
                if error.code == 404: continue
                return None
            except (OSError,ValueError,TypeError,AttributeError): return None
        return None

    def start(self):
        if os.environ.get('RIFTDOGS_NO_UPDATE_CHECK') == '1' or '--no-update-check' in sys.argv or '--self-test' in sys.argv or '--smoke-test' in sys.argv:
            return
        threading.Thread(target=self.check,daemon=True).start()

    def check(self):
        cache = SAVE.parent/'update-check.json'
        try:
            data = json.loads(cache.read_text())
            if time.time()-data.get('checked',0) < 86400:
                latest = data.get('version')
                if self.newer(latest): self.latest = latest
                self.checked = True
                return
        except (OSError,ValueError,TypeError,AttributeError): pass
        latest = self.fetch_latest()
        if self.newer(latest): self.latest = latest
        self.checked = True
        try:
            cache.parent.mkdir(parents=True,exist_ok=True)
            temp = cache.with_suffix('.tmp')
            temp.write_text(json.dumps(dict(checked=time.time(),version=latest)))
            temp.replace(cache)
        except OSError: pass


UNSAVED_TAG = 'OFFLINE GAME'   # at the ticker's right end, all session, in offline play (never counts online)


class Game:
    unsaved = False   # main() sets it for offline play: the offline game, saved on this computer, never counts online
    def __init__(self, display):
        global VIEW
        VIEW = None   # until this session's market reports the Council's view
        # Every hull's BSP tree, built in the background now rather than on a ship's first appearance in flight.
        self.ships_ready = threading.Thread(target=ships.warm, name='ships', daemon=True)
        self.ships_ready.start()
        self.alert = None
        self._save_elapsed = 0.
        self._restoring = False
        self.ship_collision_cooldown = 0.
        self.bank_amount = 50
        self.bank_custom = None
        self.help_page = self.action_tab = 0
        self.d = display
        self.p = Pilot()
        loaded = self.p.load()
        self.read_engineering_ledger()
        self.mode = 'market'
        self.updates = UpdateNotice()
        self.updates.start()
        self.map_input = None
        self.map_text = ''
        self.map_cursor = coordinates((self.p.system+1)%8)
        self.cursor_mode = False
        self.selected = self.shop_selected = 0
        self.target = (self.p.system + 1) % 8
        self.keys = set()
        self.shield = 100
        self.speed = 0
        self.world_basis = [[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]]
        self.world_epoch = uuid.uuid4().hex
        self.other_players = {}
        from comms import CommsLog
        self.comms = CommsLog()   # offline: only local() lines; main() hands it to the presence client when online
        self.comms_panel = self.comms_typing = False
        self.comms_line, self.comms_channel = '', 'ch16'   # what is being typed; ch16 or a contact's number
        self.comms_priority = 'routine'   # the next message's priority; back to routine after a Mayday or Pan-Pan
        # The full comms page: which tab, the log's filter and scroll, the selected row, the Type a number field.
        # comms_log_select counts back from the newest message the Log shows; comms_contact is the Contact filter's number.
        self.comms_return, self.comms_tab, self.comms_filter, self.comms_log_select, self.comms_select = 'market', 1, 0, 0, 0
        self.comms_contact = None
        self.comms_number_typing, self.comms_number_text = False, ''
        self.comms_unread_after = 0     # messages from this arrival number on were unread when the page opened
        self.panel_buttons = []         # the comms panel's own buttons, drawn over the market's status panel
        self.middle = cockpit.MiddleScreen()   # the cockpit's middle screen: the page the pilot picked, and the lit ones
        self.middle_buttons, self.mode_buttons = [], []   # its arrows and page buttons, and the mode list's rows
        self.traffic = []  # bot trader ships near the station
        self.market = None  # local market; replaced by the shared one online (see update_market)
        self.market_client = None
        self.checkin = None   # the check-in client (main() sets it); its thread does all the network work
        self._checkin_wait = 0.
        self.shipments,self.market_offset,self.shown_shipments = [],0.,set()
        self.economy_reports,self.market_at,self.announced_events = None,0.,set()
        self.announced_decrees = None   # decree ids already reported (seeded with those made before you arrived)
        self.radar_range = SCANNER_RANGE
        self.story = None               # the ticker story whose window is open
        self.notice_queue = []          # messages from Riftdogs waiting to pop up (show_waiting_notice)
        self.session_age = 0.           # seconds since this game was launched
        self.announced_tally = None     # the STA Tally day last reported
        self.station = [0., 0., 1500.]   # port A's centre, camera-relative
        self.station_axis = [0., 0., 1.]  # unit vector from port A towards port B, camera-relative
        self.roll = self.station_angle = 0.
        self.autodock = False
        self.autopilot_armed = False    # on when a jump began: it takes over on arrival
        self.autopilot_said = None      # 'refused' or 'arrest' once it has said why it holds short of the station
        self.autopilot_consent = False  # you radioed (R) knowing docking means arrest: it may take you in
        self.autopilot_request_in = 0.  # seconds before it radios for clearance again
        self.station_hostilities = [False]*len(SYSTEMS)
        self.station_hostile_until = [0.]*len(SYSTEMS)
        self.security_elapsed = 0.
        self.security_warning = 0
        self.security_dispatch = 0.
        self.minor_offence = None   # the world whose police you can pay off: you only flew too close
        self.station_strikes = 0
        self.station_strike_at = 0.
        self.surrendering = False
        self.station_laser_warning = False
        self.station_laser_firing = False
        self.station_laser_timer = 15.
        self.enemy_police_system = None
        self.course_assist = self.guidance_fresh = False
        self.clearance_nudged = False
        self.fine_control = False
        self.enemy = self.enemy_model = self.enemy_facing = self.enemy_up = None
        self.ship_target = None
        self.asteroids = []
        self.fragments = []
        self.sun = [1200., -500., 3500.]
        self.heat = 0.
        self.nav = 'station'
        self.nav_target = None
        self.check_flight = None   # Examiner Varga's check flight while it runs; never saved
        self.rear_view = False
        self.views_seen = dict(rear=False,target=False)
        self.planet = [-600.,240.,2400.]
        self.planet_radius = 70 + PROFILES[self.p.system][2]/100
        self.flyby_min = float('inf')
        self.assist_speed = 0.
        self.mine_objects = []
        self.jamming = self.jammer_cooldown = 0.
        self.cloaked = False
        self.enemy_kind = 'pirate'
        self.enemy_shot = None
        self.customs_checked = False
        self.cruise = None
        self.jump_charge = self.jump_warp = self.arrival = None
        self.npc_mine_timer = 25.
        self.spawn = 12
        self.cooldown = self.flash = self.laser_flash = 0.
        self.alarm = self.alarm_silenced = None
        self.alarm_sound = load_prefs()['alarm_sound']   # this computer's setting, not the save's
        self.enemy_shot = None
        self.message = 'Welcome back, Skipper.' if loaded else 'Welcome, Skipper. 9 Help, U outfitting.'
        if loaded and self.p.edited: self.message = EDITED_NOTICE
        self.view_labels = []
        self.stars = [[random.uniform(-1000,1000),random.uniform(-650,650),random.uniform(-1800,1800)] for _ in range(180)]
        self.broken_down = False
        self.breakdown_in = None
        self.guidance_worn = False
        self.disabled_ship = self.hail = None
        self.explosions,self.missiles_in_flight = [],[]
        self.faults,self.fault_timer = set(),3.
        self.assist_spawn_timer = self.distress_delay()
        self.dock_clearance = self.docking_pending = 0.
        self.rescue = None
        self.rescue_cooldown = 0.
        self.money_return = self.vms_return = 'market'
        self.outfit_return = 'market'
        self.menu_selected = 1   # Controls: Quit is first, so a stray Enter does not close the game
        self.notes_scroll = 0
        self.rename_return = 'market'
        self.intro_return = 'market'
        self.intro_page = 0
        self.intro_name_skipped = False
        self.pilot_card = None          # online: your own card from the STA registry (None offline, or not fetched)
        self.registry_job = None        # the registry request on its worker thread
        self.name_cache = {}            # pilot number -> its public history lookup (this session)
        self.name_reports = []          # name reports on their worker threads
        self.registry_fetched = False   # this session's card fetch has been started
        self.choose_name_text = ''
        self.choose_name_return = 'market'
        self.choose_name_offered = False   # the name screen opens by itself once a session
        self.registry_text = ''         # the STA registry screen's name field (VMS, then N)
        self.rename_request = None      # dict(name, request_id): the rename waiting for a clear answer
        self.registry_refresh = False   # fetch the card again once the registry is free
        self.trades_page = 0
        self.report_period = 1          # Money / Reports shows 0 today, 1 the last 7 days, 2 all time
        self.report_averages = None     # averages across commanders, from the shared market (online only)
        self.text_selection_all = False
        self.text_selection_mode = None
        self.credit_code_text = ""      # Payment codes: the code to redeem...
        self.pay_amount_text = ''       # ...and the amount to create a code for
        self.pay_field = 'code'         # the box typing goes to: 'code' or 'amount'
        self.pay_request = None         # dict(amount, request_id, at) of a create without a clear answer yet
        self.pay_recoveries = 0         # automatic recovers sent for pay_request this session
        self.pay_recheck = False        # one more recover is due once that create is PAY_SETTLE_SECONDS old
        self.last_payment_code = None   # the latest code this pilot created, shown until the game closes
        self.exchange_amount = 50
        self.feedback_text = ''
        self.feedback_type = 'bug'
        self.feedback_path = None
        self.flare_active = False  # last seen solar flare state, to announce changes
        self.job_selected = 0
        self.mouse_controls = False
        self.mouse_held = set()
        self.buttons = []
        self.running = True
        self.sale_profit,self.sale_pending = 0,False   # sales this visit not yet reported to Herbert
        self.settle_loaded_save()
        self._herbert_seen_mode = self.mode

    def settle_loaded_save(self):
        """Where a freshly loaded pilot belongs (shared by startup and adopting the server's save)."""
        self.herbert_panel = self.herbert_card = self.herbert_pending = None   # Herbert on screen: the docked panel and the flight card
        if self.p.hull <= 0: self.mode = 'dead'
        self.resume_saved_session()
        if self.p.prison:
            self.mode = 'prison'
            self.update_prison()
        elif not self.p.intro_seen and self.mode == 'market' and self.d is not None:
            self.open_utility('intro')
        if self.p.intro_seen: self.tutor.intro_closed()   # no-op unless he is still waiting for the intro to close
        # Mid-trip, the current step again a few seconds after loading; an unanswered offer, its panel again.
        self.herbert_resume = herbert.RESUME_DELAY if self.p.herbert['stage'] in ('guiding','offered') else None

    def save(self):
        self.checkpoint()

    def launch(self, departure=True):
        self.end_trading_visit()
        if departure:
            self.p.book('trips')
            self.p.flights_since_service += 1
            self.p.maintenance = min(100,self.p.maintenance+self.p.departure_wear())
        spared = self.faults_spared()   # Herbert's pilots are learning: nothing on the ship goes wrong
        self.breakdown_in = random.uniform(8,25) if departure and not spared and random.random() < self.breakdown_risk() else None
        self.guidance_worn = departure and not spared and random.random() < self.breakdown_risk()
        self.broken_down = False
        self.disabled_ship = self.hail = None
        self.explosions,self.missiles_in_flight = [],[]
        self.faults,self.fault_timer = set(),3.
        self.assist_spawn_timer = self.distress_delay()
        self.dock_clearance = self.docking_pending = 0.
        self.world_basis = [[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]]
        self.world_epoch = uuid.uuid4().hex
        self.other_players.clear()
        self.traffic = []
        self.mode = 'flight'
        self.herbert_panel = None   # his panel is for docked screens
        self.release_mouse()
        self.mouse_controls = False
        self.rear_view = False
        self.views_seen = dict(rear=False,target=False)
        # Leaving, you fly out of the port with the station behind you; arriving from hyperspace, it is ahead.
        self.station = [0.,0.,1e9] if self.p.deep_space else [0.,0.,-1500. if departure else 1500.]
        self.station_axis = unit_vector(self.station)   # port A faces you, the hull beyond it
        self.planet = [-600.,240.,2400.]
        self.planet_radius = 70 + PROFILES[self.p.system][2]/100
        self.flyby_min = float('inf')
        self.assist_speed = 0.
        self.mine_objects = []
        self.cloaked = False
        self.jamming = self.jammer_cooldown = 0.
        self.enemy_kind = 'pirate'
        self.enemy_shot = None
        self.customs_checked = False
        self.cruise = None
        self.jump_charge = self.jump_warp = self.arrival = None
        self.speed = 30
        self.enemy = self.enemy_model = self.enemy_facing = self.enemy_up = None
        self.ship_target = None
        self.npc_mine_timer = 25.
        self.spawn = 18
        self.roll = self.station_angle = 0.
        self.autodock = False
        if departure: self.autopilot_armed = False
        self.autopilot_said = None
        self.autopilot_consent = False
        self.course_assist = self.guidance_fresh = False
        self.clearance_nudged = False   # Herbert's "R now" inside the corridor, once a flight
        self.nav_target = None
        self.nav = 'course' if self.p.waypoint and galactic_distance(self.p.position,self.p.waypoint['position']) > .001 else 'station'
        self.heat = 0
        self.asteroids = [random_asteroid(position) for position in ([150.,-70.,1000.],[-250.,100.,1700.],[320.,180.,2300.])[:self.rocks_left()]]
        self.fragments = []
        self.scoop_progress = 0.
        self.sun = [1200.,-500.,3500.]
        self.ship_collision_cooldown = 0.
        self.message = 'Go slow. LEFT/RIGHT roll to match the slot.'
        if departure:
            self.herbert_ring()   # off before his call: he calls now, so this trip is the guided one
            self.herbert_report_sales()
            self.herbert_event('launched',system=self.p.system)
        self.checkpoint()

    CRITICAL = ('outfitting unavailable','thermal warning','station warning','station defence','station police','collision','breakdown','fuel exhausted','refused','seized','repair failed','mine detected','hostile contact','clearance granted','destroyed','rescued','scooped')

    @property
    def message(self):
        return getattr(self,'_message','')

    @message.setter
    def message(self,text):
        old = getattr(self,'_message','')
        self._message = text
        if text != old and any(word in text.lower() for word in self.CRITICAL):
            self.alert = dict(text=text,remaining=5.,elapsed=0.)

    def notice(self, text):
        """Routine news (traders, galactic events) never pushes an urgent warning off the screen."""
        if not self.alert: self.message = text

    def session_mode(self):
        mode = self.mode
        for _ in range(6):
            if mode in ('market','outfit','departure','launch_warning','bank','jobs','exchange','trade_deal','redeem','prison'): return 'market'
            if mode == 'trades': mode = 'money'; continue
            if mode in ('licence','registry'): mode = 'vms'; continue
            if mode in ('flight','cruise','hyperspace','dead'): return mode
            if mode == 'hail': return 'flight'
            attr = {'comms':'comms_return','money':'money_return','vms':'vms_return','help':'help_return','updates':'update_return','map':'map_return','menu':'menu_return','notes':'notes_return','rename':'rename_return','choose_name':'choose_name_return','intro':'intro_return','feedback':'feedback_return','planet_profile':'map_return','engineering':'engineering_return','cargo':'cargo_return'}.get(mode)
            if not attr: return 'flight'
            mode = getattr(self,attr,'flight')
        return 'flight'

    def checkpoint(self):
        if getattr(self,'_restoring',False): return
        # While the inbox is being settled the local save stays as uploaded: a crash then takes the server's copy.
        if getattr(self,'inbox_job',None) is not None: return
        fields = ('world_basis','world_epoch','shield','speed','station','station_axis','roll','station_angle','station_hostilities','station_hostile_until','security_elapsed','security_warning','security_dispatch','minor_offence','station_laser_warning','station_laser_timer','enemy_police_system','surrendering','autodock','autopilot_armed','course_assist','fine_control','enemy','enemy_kind',
                  'asteroids','fragments','sun','heat','nav','rear_view','planet','planet_radius',
                  'assist_speed','mine_objects','jamming','jammer_cooldown','cloaked','customs_checked',
                  'cruise','jump_warp','npc_mine_timer','spawn','cooldown','enemy_shot','broken_down','breakdown_in',
                  'disabled_ship','assist_spawn_timer','dock_clearance','docking_pending','rescue_cooldown','ship_collision_cooldown')
        state = {key:getattr(self,key) for key in fields}
        if state['nav'] == 'object': state['nav'] = 'station'
        if isinstance(state['disabled_ship'],dict) and state['disabled_ship'].get('check'): state['disabled_ship'] = None   # Varga's staged ship stays out of the save
        if isinstance(state['disabled_ship'],dict):   # its hull and heading are not saved: a restored ship is dressed afresh
            state['disabled_ship'] = {k:v for k,v in state['disabled_ship'].items() if k not in ('model','facing','up')}
        data = dict(vars(self.p))
        data['_session'] = dict(schema=1,commander=self.p.commander_id,saved_at=time.time(),mode=self.session_mode(),state=state)
        try:
            self.p.validate()
            SAVE.parent.mkdir(parents=True,exist_ok=True)
            temp = SAVE.with_suffix('.tmp')
            # Offline saves carry a seal; a server slot's save is audited by the server instead, and never uploads one.
            temp.write_text(json.dumps(data if getattr(self,'remote_save',None) else seal.sealed(data),allow_nan=False),encoding='utf-8')
            temp.replace(SAVE)
            self._save_elapsed = 0.
            if getattr(self,'remote_save',None): self.remote_save.offer(data)
        except (OSError,ValueError,TypeError) as error:
            self.message = 'Could not save current ship state: '+str(error)

    def request_exit(self):
        self.release_mouse()
        self.poll_inbox()
        if self.inbox_busy():
            # Don't wait on the network to quit. Uploads stay held and the local save stays as uploaded; the
            # persisted settle_unknown makes the next start take the server's copy if the settlement landed.
            self.remote_save.mark_settle_unknown()
        self.end_check_flight('aborted',say=False)   # quitting mid-test is a fail; the attempt time was saved at booking
        self.checkpoint()
        self.running = False

    def resume_saved_session(self):
        try:
            session = json.loads(SAVE.read_text()).get('_session')
            if session is None: return
            if session['schema'] != 1 or session['commander'] != self.p.commander_id: raise ValueError('session identity')
            mode,state = session['mode'],session['state']
            if mode not in ('market','flight','cruise','hyperspace','dead') or not isinstance(state,dict): raise ValueError('session mode')
            def finite_tree(value,depth=0):
                if depth > 10: return False
                if value is None or type(value) in (str,bool): return True
                if type(value) in (int,float): return math.isfinite(value)
                if isinstance(value,list): return len(value) <= 300 and all(finite_tree(v,depth+1) for v in value)
                if isinstance(value,dict): return len(value) <= 70 and all(finite_tree(v,depth+1) for v in value.values())
                return False
            if not finite_tree(state): raise ValueError('invalid simulation data')
            basis = state.get('world_basis',self.world_basis)
            if type(basis) is not list or len(basis) != 3 or any(type(row) is not list or len(row) != 3 or any(type(v) not in (int,float) for v in row) or abs(sum(v*v for v in row)-1) > .001 for row in basis): raise ValueError('world frame')
            for key in ('station','planet','sun'):
                if not isinstance(state.get(key),list) or len(state[key]) != 3 or not all(type(n) in (int,float) for n in state[key]): raise ValueError('geometry')
            for key in ('shield','speed','roll','station_angle','planet_radius','spawn','rescue_cooldown'):
                if type(state.get(key)) not in (int,float): raise ValueError('simulation scalar')
            if not 0 <= state['shield'] <= 100 or not -200 <= state['speed'] <= 400: raise ValueError('ship state')
            if state.get('enemy') is not None and (not isinstance(state['enemy'],list) or len(state['enemy']) != 5): raise ValueError('contact')
            if mode == 'cruise' and (not isinstance(state.get('cruise'),dict) or state['cruise'].get('duration',0) <= 0): raise ValueError('cruise')
            if mode == 'hyperspace' and not isinstance(state.get('jump_warp'),dict): raise ValueError('warp')
            for key in ('cruise','jump_warp'):
                destination = state.get(key,{}).get('destination') if isinstance(state.get(key),dict) else None
                if isinstance(destination,dict) and destination.get('name') in RENAMED_SYSTEMS:
                    destination['name'] = RENAMED_SYSTEMS[destination['name']]
            # Only restore fields already belonging to the simulation; never arbitrary attributes.
            allowed = set(vars(self)) - {'d','p','keys','buttons','updates','running','_message','alert','_restoring'}
            for key,value in state.items():
                if key in allowed: setattr(self,key,value)
            # Hulls and headings are never saved: a restored enemy or disabled ship gets them afresh.
            if self.enemy is not None: self.dress_enemy()
            else: self.enemy_model = self.enemy_facing = self.enemy_up = None
            if isinstance(self.disabled_ship,dict): self.dress_disabled(self.disabled_ship)
            axis = state.get('station_axis')
            # A session from before 0.14 (or a damaged axis) gets the facing axis: port A towards you.
            if type(axis) is not list or len(axis) != 3 or any(type(v) not in (int,float) for v in axis) or abs(sum(v*v for v in axis)-1) > .001:
                self.station_axis = unit_vector(self.station)
            self.mode = 'dead' if self.p.hull <= 0 else mode
            self.ship_target = None
            self.jump_charge = None
            # A charge doesn't survive a resume, so the Autopilot armed for it is off (the catch-up must not fly an
            # approach while you're away). Mid-hyperspace it stays armed and takes over on arrival.
            jump_cancelled = self.autopilot_armed and mode != 'hyperspace'
            if jump_cancelled: self.autodock = self.autopilot_armed = False
            self.keys.clear()
            self._restoring = True
            elapsed = max(0,time.time()-float(session['saved_at']))
            remaining = min(elapsed,2400.)
            while remaining > .001 and self.mode in ('flight','cruise','hyperspace'):
                step = min(.5,remaining)
                self.ship_collision_cooldown = max(0,self.ship_collision_cooldown-step)
                self._update_simulation(step)
                remaining -= step
            if elapsed > 2400 and self.mode in ('flight','cruise','hyperspace'):
                # Bounded offline catch-up, then rescue rather than resetting the danger away.
                self.mode = 'flight'
                self.rescue_cooldown = 0
                self.open_distress()
                if self.rescue:
                    if not self.rescue['covered']:
                        self.rescue['offers'] = [dict(name='Unattended recovery',percent=50,counters=2)]
                        self.rescue['selected'] = 0
                    self.accept_rescue()
                    self.message = 'Drifted too long: salvage recovery applied.'
            elif self.mode == 'dead': self.message = 'Ship destroyed while you were away. Bank and stored cargo kept.'
            elif elapsed >= 1 and mode != 'market': self.message = f'Back after {int(elapsed)}s away.'
            if jump_cancelled: self.message = (self.message+' ' if self.message else '')+'Autopilot off: jump cancelled.'
            self._restoring = False
            self.checkpoint()
        except FileNotFoundError: pass
        except (OSError,ValueError,KeyError,TypeError,AttributeError,OverflowError) as error:
            self._restoring = False
            self.mode = 'dead' if self.p.hull <= 0 else 'flight'
            self.broken_down = True
            self.speed = 0
            self.message = 'Recovery failed; progress kept. Ctrl+E distress. '+str(error)[:45]

    def threat(self):
        """What the alarm is sounding for in flight, most urgent first (None: all clear)."""
        if self.mode not in ('flight','cruise'): return None
        if self.enemy_shot: return 'UNDER FIRE'
        if self.enemy: return 'HOSTILE '+('POLICE' if self.enemy_kind == 'police' else 'SHIP')
        if self.flash: return 'TAKING DAMAGE'
        if any(m[5] != 'player' and 0 < m[2] < 600 and abs(m[0]) < 120 and abs(m[1]) < 120 for m in self.mine_objects): return 'MINE AHEAD'
        if any(35 < r[2] < 300 and abs(r[0]) < 60 and abs(r[1]) < 60 for r in self.asteroids): return 'COLLISION'
        if self.heat >= 70: return 'OVERHEATING'
        return None

    def update_alarm(self, dt):
        threat = self.threat()
        # A silenced alarm stays quiet until the danger passes; a new kind of danger sounds again.
        if threat is None: self.alarm_silenced = None
        self.alarm = threat if threat and threat not in (self.alarm_silenced or ()) else None
        self.alarm_beep = max(0,getattr(self,'alarm_beep',0)-dt)
        if self.alarm and self.alarm_beep <= 0:
            self.alarm_beep = ALARM_EVERY
            if self.alarm_sound and self.d and hasattr(self.d,'beep'): self.d.beep(ALARM_CHIRP)

    def toggle_alarm_sound(self):
        self.alarm_sound = not self.alarm_sound
        save_prefs(dict(load_prefs(),alarm_sound=self.alarm_sound))
        self.message = 'Alarm sound on.' if self.alarm_sound else 'Alarm sound off; warnings still show.'

    def silence_alarm(self):
        if not getattr(self,'alarm',None): return
        # Silencing a fight covers the whole fight: the ship, its shots and the hits.
        fight = {'UNDER FIRE','HOSTILE SHIP','HOSTILE POLICE','TAKING DAMAGE'}
        self.alarm_silenced = (self.alarm_silenced or set()) | ({self.alarm} | (fight if self.alarm in fight else set()))
        self.alarm = None
        self.message = 'Alarm silenced until a new danger.'

    def update(self,dt):
        before = self.mode
        self.session_age = getattr(self,'session_age',0.)+min(dt,1.)
        self.show_waiting_notice()
        if self.comms_shown() or self.mode == 'comms': self.comms.mark_read()   # what the panel or page shows has been seen
        if self.comms_typing and not self.comms_shown(): self.comms_typing,self.comms_line = False,''
        self.update_middle()
        if self.comms_number_typing and self.mode != 'comms': self.comms_number_typing,self.comms_number_text = False,''
        # Play time for Money / Reports, written to the ledger every ten seconds or so.
        self.play_seconds = getattr(self,'play_seconds',0.)+min(dt,1.)
        if self.mode in ('intro','prison'): self.play_seconds = 0.
        elif self.play_seconds >= 10: self.p.book('seconds',self.play_seconds); self.play_seconds = 0.
        if self.alert:
            self.alert['remaining'] -= dt
            self.alert['elapsed'] += dt
            if self.alert['remaining'] <= 0: self.alert = None
        self.ship_collision_cooldown = max(0,self.ship_collision_cooldown-dt)
        self.update_market()
        self.surface_update_required()
        self.poll_inbox()
        self.poll_licence()
        self.poll_registry()
        self.surface_rolled_back()
        self.resume_saved_payment()
        self.recheck_payment()
        flare = solar_flare() > 0
        if flare != self.flare_active:
            self.flare_active = flare
            if self.mode != 'intro':
                self.message = ('SOLAR FLARE: deep-space comms down. No remote prices or relay.' if flare
                                else 'Solar flare over: comms restored.')
        self.update_job(dt)
        if self.enemy_shot:
            self.enemy_shot['remaining'] -= dt
            if self.enemy_shot['remaining'] <= 0: self.enemy_shot = None
        self.refresh_station_hostility()
        self.update_prison()
        if self.mode == 'feedback' and self.feedback_return in FEEDBACK_KEEPS_FLYING:
            # The galaxy is shared: writing a report doesn't stop your ship. What happens meanwhile is where Ctrl+0 goes back to.
            self.mode = self.feedback_return
            self.keys.clear()   # what is typed into the report never flies or fires the ship (Space fired on the station)
            try: self._update_simulation(dt)
            finally: self.feedback_return,self.mode = self.mode,'feedback'
        else: self._update_simulation(dt)
        self.update_check_flight(dt)
        self.update_alarm(dt)
        self.update_shared_presence()
        self._checkin_wait += dt
        if self._checkin_wait >= 1: self._checkin_wait = 0.; self.poll_checkin(); self.herbert_tick(1.0)
        self.herbert_watch()
        self._save_elapsed += dt
        if self._save_elapsed >= 2 or before != self.mode:
            self.checkpoint()

    def surface_rolled_back(self, resume=True):
        """The server refused a save: adopt its last good one (checked once per frame), or say it could not be done.
        Returns True if a server save was adopted. A payment code create still without a clear answer is then
        asked again (`resume`): the adopted save may hold its charge, and the code comes back with the replay."""
        remote = getattr(self,'remote_save',None)
        if not remote: return False
        notice,remote.refused_notice = remote.refused_notice,None
        if notice: self.message = notice
        save = remote.rolled_back
        if save is None: return False
        remote.rolled_back = None
        mode = self.mode
        self.adopt_server_save(save,remote.rejected_message)
        if mode in ('redeem','registry') and self.mode == 'market': self.mode = mode   # still docked: stay on the screen
        if resume: self.resume_payment()
        return True

    def adopt_server_save(self, save, message=None):
        """Replace everything with the server's save by the startup path (pilot, then its saved session), and say why."""
        from save_sync import atomic,canonical
        try: atomic(SAVE,canonical(save))
        except (OSError,ValueError):
            self.message = 'Could not store the server\'s save.'
            return False
        fresh = Pilot()
        if not fresh.load():
            self.message = 'Could not read the server\'s save.'
            return False
        self.end_check_flight('aborted',say=False)
        self.p.__dict__.update(vars(fresh))
        # Trades not yet sent belong to the branch just discarded: the server must never book them.
        if getattr(self,'market_client',None): self.market_client.discard_queued()
        self.mode = 'market'
        self.enemy = self.enemy_model = self.enemy_facing = self.enemy_up = self.rescue = self.hail = self.disabled_ship = None
        self.cruise = self.jump_warp = self.arrival = self.jump_charge = None
        self.settle_loaded_save()
        if message is None: message = getattr(getattr(self,'remote_save',None),'rejected_message',None)
        self.message = message or 'The server kept your last good save.'
        return True

    def surface_update_required(self):
        """The server wants a newer game (seen by the save, market or presence thread): say so once; offline play carries on."""
        remote = getattr(self,'remote_save',None)
        text = remote.update_required if remote else None
        if not text or getattr(self,'_update_noticed',False): return
        self._update_noticed = True
        self.update_required = text
        self.message = text

    def presence_state(self):
        mode = self.session_mode()
        status = {'market':'docked','dead':'destroyed','cruise':'transit','hyperspace':'transit'}.get(mode,'flight')
        if self.p.deep_space and status == 'flight': status = 'deep-space'
        position = [-sum(axis[j]*self.station[j] for j in range(3)) for axis in self.world_basis]
        velocity = [axis[2]*self.speed for axis in self.world_basis]
        # Your nose and screen-up, in the world frame. Screen-up in camera space is the point project() puts straight
        # above the view centre at this roll: (sin roll, -cos roll, 0) (y runs down the screen).
        up = (math.sin(self.roll),-math.cos(self.roll),0.)
        facing = unit_vector([axis[2] for axis in self.world_basis])
        up = unit_vector([sum(axis[j]*up[j] for j in range(3)) for axis in self.world_basis])
        return dict(system=self.p.system,mode=status,position=position if status == 'flight' else [0.,0.,0.],
                    velocity=velocity if status == 'flight' else [0.,0.,0.],epoch=self.world_epoch,facing=facing,up=up)

    @property
    def tutor(self):
        """Herbert's behaviour over the pilot's saved state; follows the state whenever the pilot is replaced."""
        tutor = getattr(self,'_tutor',None)
        if tutor is None or tutor.state is not self.p.herbert: tutor = self._tutor = herbert.Tutor(self.p.herbert)
        return tutor

    PLAIN_DOCKED = 'Docked. 2 VMS, 3 Money, 1 Nav.'

    def herbert_say(self, lines, message_line=True, asked=False):
        """His lines go to the comms log as direct messages. The newest also goes on the message line unless that holds
        something more important. Docked, they open his panel (all of them, with the choices for where the trip is) on
        the market screen; said on another docked screen they wait for the market, unless the pilot asked for him
        there (`asked`: Ctrl+H, Call Herbert, a choice on his panel), and never open over the launch warning. Flying,
        the newest goes on his card: while guiding or giving a lesson it stays until the next line (a step, even one
        asked for again; a lesson's done line is timed, the lesson cleared first), anything else (an on-call answer, a farewell) for HERBERT_CARD_SECONDS. Flying, the middle screen never turns
        by itself: his call lights the Comms page, which turns to it only when the pilot asked for him."""
        if not lines: return
        self.herbert_lesson_yields()
        for line in lines: self.comms.local('HERBERT',str(line),channel='direct')   # plain text: the log keeps str only
        calling = herbert.CALL_LINE in lines
        if self.session_mode() == 'market':
            self.herbert_card = None
            if self.mode == 'market' or (asked and self.mode != 'launch_warning'):
                if calling: self.comms.mark_read()   # read on his panel
                self.herbert_show(lines)
            else:
                self.herbert_panel = None
                self.herbert_pending = self.herbert_waiting(lines)
        else:
            if calling and asked and self.mode in COMMS_PAGE_MODES: self.select_page('comms')   # the pilot's own choice
            last = lines[-1]
            timed = self.p.herbert['stage'] != 'guiding' and self.p.licence['lesson'] is None   # a lesson stays, as guiding
            self.herbert_panel = self.herbert_pending = None
            self.herbert_card = dict(text=str(last),face=getattr(last,'face',None) or 'speaking',who='herbert',
                                     until=time.monotonic()+HERBERT_CARD_SECONDS if timed else None)
        if message_line and self.herbert_may_take_message_line():
            self._message = 'Herbert: '+str(lines[-1])   # past the setter: his words are never a ship announcement

    HERBERT_OFFER = ['Show me the ropes',"No thanks, I'll fly solo"]
    HERBERT_STEP = ['Got it','Say again','Wave him off']

    HERBERT_NEXT = 'Next'

    def herbert_show(self, lines, face=None):
        """Open his docked panel on these lines, one line a page (Kenton, 2026-11-29: one sentence a screen): each page
        but the last has a Next button, and the last has the choices for the stage now and `face` (else its own)."""
        self.herbert_lesson_yields()
        stage = self.p.herbert['stage']
        lesson = self.p.licence['lesson'] is not None
        choices = self.HERBERT_OFFER if stage == 'offered' else self.HERBERT_STEP if stage == 'guiding' or lesson else ['Got it']
        faces = [getattr(line,'face',None) or 'speaking' for line in lines]
        lines,face = [str(line) for line in lines],face or faces[-1]
        faces[-1] = face
        if stage == 'offered': self.herbert_offer_shown = (lines,face)   # for showing it again unanswered
        self.herbert_pending = None
        self.herbert_panel = dict(lines=lines[:1],face=faces[0],choices=[self.HERBERT_NEXT] if len(lines) > 1 else list(choices),
                                  selected=0,hits=[],mode=self.mode,who='herbert',pages=list(zip(lines[1:],faces[1:])),
                                  final=list(choices))

    def herbert_turn_page(self, panel):
        """His panel's next page: the next line, with Next again unless it is the last, which has the panel's choices."""
        (text,face),rest = panel['pages'][0],panel['pages'][1:]
        self.herbert_panel = dict(panel,lines=[text],face=face,choices=[self.HERBERT_NEXT] if rest else list(panel['final']),
                                  selected=0,hits=[],pages=rest)

    def varga_say(self, key, untimed=False, **fmt):
        """Examiner Varga's line for this key (placeholders filled from fmt), as Herbert's are shown: docked, her panel
        (a Got it button) on the screen the pilot is on, except over the launch warning; flying, her card for
        HERBERT_CARD_SECONDS, or (`untimed`, during her check flight) until her next line or the end of the test.
        She goes in the comms log too. Herbert's own panel and pending lines are left alone."""
        text,face = examiner.line(key,**fmt),examiner.face_for(key)
        self.comms.local('EXAMINER VARGA',text,channel='direct')
        if self.session_mode() == 'market':
            self.herbert_card = None
            if self.mode != 'launch_warning':
                self.herbert_panel = dict(lines=[text],face=face,choices=['Got it'],selected=0,hits=[],mode=self.mode,who='varga')
        else:
            self.herbert_panel = None
            self.herbert_card = dict(text=text,face=face,who='varga',until=None if untimed else time.monotonic()+HERBERT_CARD_SECONDS)

    def herbert_waiting(self, lines, face=None):
        """Lines kept for his panel until the pilot is on the market screen, with the stage they were said in."""
        return dict(lines=[str(line) for line in lines],face=face or getattr(lines[-1],'face',None) or 'speaking',
                    stage=self.p.herbert['stage'])

    def herbert_panel_here(self):
        """His panel stays on the screen it opened on. If the game changed screens under it (the launch warning, the
        departure screen), it closes and waits for the market. Returns the panel, or None."""
        panel = self.herbert_panel
        if panel is not None and panel.get('mode',self.mode) != self.mode:
            self.herbert_panel = None
            if panel.get('who','herbert') != 'herbert': return None   # hers does not wait for the market
            self.herbert_pending = self.herbert_waiting(panel['lines']+[text for text,_ in panel.get('pages',())],panel['face'])
            if panel.get('more'): self.herbert_pending['more'] = panel['more']   # the rest of his note
        return self.herbert_panel

    def herbert_reopen_offer(self):
        """The unanswered offer on his panel again, without saying it again (no comms-log entry)."""
        if not self.tutor.offering() or self.session_mode() != 'market' or self.mode == 'launch_warning': return
        shown = getattr(self,'herbert_offer_shown',None)
        if shown: self.herbert_show(*shown)
        else: self.herbert_show([herbert.CALL_LINE],herbert.FACE_OF['call'])   # after loading: the offer as he made it

    def herbert_choose(self, index):
        """Run the panel's choice at index (the panel closes first; what he says next may open it again)."""
        panel = self.herbert_panel
        if panel is None or not 0 <= index < len(panel['choices']): return
        label = panel['choices'][index]
        self.herbert_panel = None
        if panel.get('pages'): return self.herbert_turn_page(panel)   # Next: his next line
        if panel.get('more'): return self.herbert_note(panel['more'])   # the next page of his note
        if label == self.HERBERT_OFFER[0]:
            self.herbert_plan()
            self.herbert_say(self.tutor.accept(self.herbert_context()),asked=True)   # answered where the pilot is
        elif label == self.HERBERT_OFFER[1]: self.herbert_say(self.tutor.decline(self.herbert_context()),asked=True)
        elif label == 'Say again':
            if self.p.licence['lesson']: self.herbert_say(herbert.lesson_lines(self.p.licence['lesson']),message_line=False,asked=True)
            else: self.call_herbert()
        elif label == 'Wave him off': self.wave_herbert_off()

    HERBERT_MODIFIERS = range(1073742048,1073742056)   # Ctrl, Shift, Alt and GUI pressed alone

    def herbert_panel_key(self, k, ctrl=False):
        """While his panel is open: Tab and Right move the highlight on, Left back, Enter chooses (returns True: the key
        is used). While he guides, the trading keys (Up/Down, B, S) do their job and leave the panel up. Any other key
        closes the panel and goes on to do its usual job (returns False)."""
        panel = self.herbert_panel_here()
        if panel is None or k in self.HERBERT_MODIFIERS or getattr(self,'story',None): return False   # under a story window
        if not ctrl and k in (TAB,RIGHT,LEFT):
            panel['selected'] = (panel['selected']+(-1 if k == LEFT else 1))%len(panel['choices'])
            return True
        if not ctrl and k == 13:
            self.herbert_choose(panel['selected'])
            return True
        if not ctrl and k in self.TRADING_KEYS and panel.get('final',panel['choices']) == self.HERBERT_STEP:
            return False   # guiding: buying and selling go on under his panel, which stays up with the instruction
        self.herbert_panel = None
        return False

    TRADING_KEYS = (UP,DOWN,ord('b'),ord('s'))

    def herbert_panel_click(self, x, y):
        """A click on one of his choices runs it (True); anywhere else is handled as usual and closes the panel, except
        while he guides: then his instruction stays up, as for the trading keys (a new pilot clicks the cargo he names)."""
        panel = self.herbert_panel_here()
        if panel is None: return False
        for (bx,by,w,h),index in panel['hits']:
            if bx <= x < bx+w and by <= y < by+h:
                self.herbert_choose(index)
                return True
        if panel.get('final',panel['choices']) != self.HERBERT_STEP: self.herbert_panel = None
        return False

    def herbert_watch(self):
        """Each frame: the panel only docked and the card only flying; a timed card goes when its time is up; lines
        kept for the market open his panel there (if still for the stage he is in); and an unanswered offer comes back
        once each time the pilot returns to the market from another docked screen."""
        seen,self._herbert_seen_mode = getattr(self,'_herbert_seen_mode',self.mode),self.mode
        docked = self.session_mode() == 'market'
        if docked:
            self.herbert_card = None
            self.herbert_panel_here()
        else: self.herbert_panel = self.herbert_pending = None
        card = self.herbert_card
        if card and card['until'] is not None and time.monotonic() >= card['until']: self.herbert_card = None
        if docked: self.herbert_note()
        if not (docked and self.mode == 'market' and self.herbert_panel is None): return
        pending,self.herbert_pending = getattr(self,'herbert_pending',None),None
        if pending and pending['stage'] == self.p.herbert['stage']:
            self.herbert_show(pending['lines'],pending['face'])
            if pending.get('more'): self.herbert_panel['more'] = pending['more']
        elif seen != 'market' and self.tutor.offering(): self.herbert_reopen_offer()
        if self.herbert_panel is None and not getattr(self,'story',None): self.morrow_alpha()

    def morrow_alpha(self):
        """Once per pilot, after Herbert's guided trip, Ada Morrow's word about the alpha test: her panel (Got it) on the
        market screen, once his own panel is closed. Herbert's state keeps that she has said it."""
        if not herbert.alpha_due(self.p.herbert): return
        text,face = morrow.line('alpha'),morrow.face_for('alpha')
        self.comms.local(morrow.NAME,text,channel='direct')
        self.herbert_panel = dict(lines=[text],face=face,choices=['Got it'],selected=0,hits=[],mode=self.mode,who='ada')
        self.p.herbert['alpha_said'] = True
        self.checkpoint()

    def herbert_card_hidden(self):
        """The card gives way to the alarm banner, an incoming-fire warning and the thermal warning."""
        return bool(self.alarm) or bool(self.enemy_shot) or self.heat >= 70

    def herbert_portraits(self, who='herbert'):
        """His faces (or hers, who='varga') as textures, loaded once per display on first use ({} without a real display). Loading sets SDL's
        scale-quality hint for the portraits only: it is put back so text textures made afterwards stay crisp."""
        d = self.d
        if not isinstance(d,Display): return {}
        cache = self.__dict__.setdefault('_herbert_portraits',{})
        cached = cache.get(who)
        if cached and cached[0] is d: return cached[1]
        hint = b'SDL_RENDER_SCALE_QUALITY'
        before = bind(d.sdl,'SDL_GetHint',C.c_char_p,[C.c_char_p])(hint)
        portraits = herbert_view.load_portraits(d,who)
        bind(d.sdl,'SDL_SetHint',C.c_int,[C.c_char_p,C.c_char_p])(hint,before if before is not None else b'0')
        cache[who] = (d,portraits)
        return portraits

    def draw_herbert(self):
        """Drawn last, over everything: his panel on any docked screen, or his card while flying (on the flight view
        and the chart only, and not while an alarm, incoming fire or the thermal warning is showing)."""
        base = self.session_mode()
        panel = self.herbert_panel_here() if base == 'market' else None
        if panel is not None and base == 'market' and not getattr(self,'story',None):   # a story window stays on top
            panel['hits'] = herbert_view.draw_panel(self.d,self.herbert_portraits(panel.get('who','herbert')),panel['face'],panel['lines'],panel['choices'],panel['selected'],who=panel.get('who','herbert'))
        card = self.herbert_card
        if card is None or base == 'market' or self.herbert_card_hidden(): return
        if card['until'] is not None and time.monotonic() >= card['until']: return
        rect = herbert_view.card_rect_for(self.mode)
        if rect: herbert_view.draw_card(self.d,self.herbert_portraits(card.get('who','herbert')),card['face'],card['text'],rect,who=card.get('who','herbert'))

    def herbert_may_take_message_line(self):
        """Docked, only the plain "Docked" line gives way (never customs, a fine or a flare notice); anywhere, a
        warning stays. Clearance granted is shown in its own announcement box, so the docking hint may follow it."""
        text = self.message.lower()
        if text.startswith('herbert: '): return True   # his own last word, whatever it mentions
        if text.startswith('docked'): return self.message == self.PLAIN_DOCKED
        if 'solar flare' in text: return False
        return not any(word in text for word in self.CRITICAL if word != 'clearance granted')

    def herbert_context(self, **extra):
        p = self.p
        here = None if p.deep_space else p.system
        course = p.waypoint if isinstance(p.waypoint,dict) and p.waypoint.get('position') else None
        course_set = bool(course) and galactic_distance(p.position,course['position']) > .001
        plan = p.herbert['plan']
        ctx = dict(system=here,system_name=SYSTEMS[here][0] if here is not None else 'deep space',
                   docked=self.session_mode() == 'market',cargo=sum(p.cargo),course_set=course_set,
                   fuel=float(p.fuel),fuel_needed=self.jump_fuel_to(course) if course_set else None,
                   under_attack=self.enemy is not None and self.session_mode() == 'flight',
                   can_afford=self.herbert_can_afford(),
                   plan_good_name=plan['good'] if plan else None,
                   plan_system_name=SYSTEMS[plan['system']][0] if plan and 0 <= plan['system'] < len(SYSTEMS) else None)
        ctx.update(extra)
        return ctx

    def herbert_can_afford(self):
        """Docked: whether the wallet buys a tonne of any legal good in stock here (elsewhere: assumed so)."""
        if self.session_mode() != 'market' or self.p.deep_space: return True
        here = self.p.system
        def stocked(good):
            stock = stock_level(here,good)
            return stock is None or stock > 0
        return any(quote(here,good,True) <= self.p.credits for good in range(len(GOODS)) if good not in ILLEGAL and stocked(good))

    def herbert_plan(self):
        """What to suggest: the trade that makes most on the whole trip from this station to a port a full tank reaches
        (see herbert.pick_trade), for the hold space and credits the pilot has; with legal cargo aboard, for that cargo."""
        if self.p.deep_space: return
        here = self.p.system
        legal = [name for i,name in enumerate(GOODS) if i not in ILLEGAL]
        def buy_price(name):
            good = GOODS.index(name)
            stock = stock_level(here,good)
            return None if stock is not None and stock <= 0 else quote(here,good,True)
        def sell_price(system, name):
            return None if solar_flare() else quote(system,GOODS.index(name),False)
        reachable = sorted(self.systems_in_range(FUEL_CAPACITY),key=lambda j:galactic_distance(self.p.position,coordinates(j)))
        industrial = [i for i in range(len(SYSTEMS)) if SYSTEMS[i][1] == 'Industrial']
        held = {GOODS[i]:n for i,n in enumerate(self.p.cargo) if n > 0 and i not in ILLEGAL}
        if held:
            # Already bought: where the goods aboard make most, by what was paid for them (already spent: the
            # credits passed just cover them), each for the tonnes held. Nothing pays: the biggest load to the nearest port.
            def paid(name):
                good = GOODS.index(name)
                return self.p.cargo_paid[good]/self.p.cargo[good] if self.p.cargo_paid[good] > 0 else quote(here,good,True)
            picks = [(trade['margin']*held[name],trade) for name in held
                     for trade in [herbert.pick_trade(here,[name],paid,sell_price,reachable,paid(name)*held[name]+1,held[name],GOODS[0],industrial)]
                     if trade['margin'] is not None]
            if picks: trade = max(picks,key=lambda pick: pick[0])[1]
            else:
                away = [j for j in reachable if j != here] or [here]
                trade = dict(good=max(held,key=held.get),system=away[0],margin=None)
        else:
            room = max(0,self.p.capacity-sum(self.p.cargo))
            trade = herbert.pick_trade(here,legal,buy_price,sell_price,reachable,self.p.credits,room,GOODS[0],industrial)
        self.tutor.set_plan(trade)

    def herbert_report_sales(self):
        """Tell him about the sales made this visit, once, with their total profit (one 'sold' per finished sale)."""
        if not self.sale_pending: return
        profit,self.sale_profit,self.sale_pending = self.sale_profit,0,False
        self.herbert_event('sold',profit=profit)

    def licence_skill(self, skill):
        """Log a Trade Dog Licence logbook skill the first time it happens, and save quietly."""
        place = 'deep space' if self.p.deep_space else SYSTEMS[self.p.system][0]
        if not licence.record_skill(self.p.licence,skill,time.time(),place): return
        self.checkpoint()
        if not self.alert or self.alert['text'] == self.message:   # joins the message already up (even one that raised its own alert); never pushes an unrelated warning off
            note = f'Logbook: {licence.SKILL_NAMES[skill]} recorded.'
            self.message = f'{self.message} {note}' if self.message else note
        self.herbert_lesson_done(skill)

    def herbert_lesson_yields(self):
        """A lesson in hand gives way to his first trip: once he offers it or guides it, the lesson is dropped."""
        if self.p.licence['lesson'] and self.p.herbert['stage'] in ('offered','guiding'):
            self.p.licence['lesson'] = None

    def herbert_lesson_done(self, skill):
        """Ends Herbert's lesson for this skill: he says the done line (the lesson is cleared first, so his panel
        offers just Got it). A lesson for another skill carries on."""
        rec = self.p.licence
        if rec['lesson'] != skill: return
        rec['lesson'] = None
        self.checkpoint()
        self.herbert_say(herbert.lesson_lines(skill,-1),message_line=False)

    def licence_view(self, which):
        """Views skill: the rear view and a picked target in one flight."""
        self.views_seen[which] = True
        if all(self.views_seen.values()): self.licence_skill('views')

    # --- Examiner Varga's check flight: four marked parts in the normal flight loop (see licence.CHECK_PARTS) ---
    CHECK_BRIEF_DELAY = 3.     # seconds from her word on one part to her brief for the next
    CHECK_ASIDE_GAP = 4.       # Herbert never speaks while her card is newer than this
    CHECK_BEACON_RANGE = 6000.
    CHECK_BEACON_OFF_AXIS = 60.   # degrees off the station's launch axis
    CHECK_BEACON_REACHED = 300.
    CHECK_DISTRESS_BEYOND = 3000.

    def book_check_flight(self):
        """Docked only: book Varga's check flight, or she says why not (a skill still to show, the wait before a
        retake). Booking counts as the attempt (saved now), so quitting mid-test still means the 30-minute wait."""
        if self.session_mode() != 'market' or self.p.deep_space:
            self.message = 'Book the check flight docked.'
            return
        if self.check_flight:
            self.message = 'Your check flight is under way.'
            return
        rec,now = self.p.licence,time.time()
        if not self.licence_online() and not rec['passed']: return self.varga_say('online_only')   # a true offline save: no licence
        ok,reason = licence.can_book(rec,now)
        if not ok:
            missing = [s for s in licence.SKILLS if rec['skills'].get(s) is None]
            if rec['passed']: self.message = reason
            elif missing: self.varga_say('not_ready',skill=licence.SKILL_NAMES[missing[0]])
            else: self.varga_say('wait',minutes=max(1,math.ceil((licence.RETAKE_SECONDS-(now-rec['last_attempt']))/60)))
            return
        rec['last_attempt'] = now
        self.autodock = self.autopilot_armed = False   # manual flight only during her test
        self.check_flight = dict(part='launch',started=now,part_started=0.,marks={},beacon=None,
                                 clock=0.,system=self.p.system,launched=None,radioed=None,jumped=False,acked=None,
                                 said=[],varga_at=0.,varga_card=None,aside=False,asides=random.sample(examiner.HERBERT_ASIDES,len(examiner.HERBERT_ASIDES)))
        self.checkpoint()
        self.check_say('booked')

    def check_objects(self):
        """The scene's own objects that fly with the world (the marker beacon)."""
        cf = self.check_flight
        return [cf['beacon']] if cf and cf['beacon'] is not None else []

    def check_say(self, key):
        """Varga during her test: her card stays until her next line (untimed)."""
        self.varga_say(key,untimed=True)
        cf,card = self.check_flight,self.herbert_card
        if cf:
            cf['varga_at'] = cf['clock']
            cf['varga_card'] = dict(card) if card and card.get('who') == 'varga' else None   # hers to put back

    def check_ship(self):
        """The staged distress ship, while it is still there."""
        ship = self.disabled_ship
        return ship if isinstance(ship,dict) and ship.get('check') else None

    def check_flight_radio(self):
        """A docking request or a sent radio message: station control called, for the launch part."""
        cf = self.check_flight
        if cf and cf['part'] == 'launch' and cf['launched'] is not None and cf['radioed'] is None: cf['radioed'] = cf['clock']

    def update_check_flight(self, dt):
        """Each frame while the test runs: its clock, the aborts, the part under way, her queued lines, his aside."""
        cf = self.check_flight
        if not cf: return
        cf['clock'] += dt
        now = cf['clock']
        if (self.mode in ('dead','hyperspace') or self.p.hull <= 0 or self.p.deep_space or self.p.system != cf['system']):
            return self.end_check_flight('aborted')
        self.assist_spawn_timer = 1e9   # no other distress call while she is examining
        if self.autodock or self.autopilot_armed:   # manual flight only: an Autopilot armed through a jump goes off
            self.autodock = self.autopilot_armed = False
            self.message = CHECK_FLIGHT_MANUAL
        flying = self.session_mode() in ('flight','cruise')
        part,elapsed = cf['part'],now-cf['part_started']
        if part == 'launch':
            if cf['launched'] is None:
                if flying:
                    cf['launched'] = now
                    self.check_say('brief_launch')
            elif cf['radioed'] is not None or now-cf['launched'] >= 60:
                mark = (5 if cf['launched'] <= 120 else 0)+(5 if cf['radioed'] is not None and cf['radioed']-cf['launched'] <= 60 else 0)
                self.check_part_done(mark)
        elif part == 'beacon':
            if self.mode in ('cruise','hyperspace') or self.jump_charge: cf['jumped'] = True
            if self.mode == 'flight' and math.sqrt(sum(v*v for v in cf['beacon'])) <= self.CHECK_BEACON_REACHED:
                mark = 0 if cf['jumped'] else max(2,10-math.ceil(max(0.,elapsed-240)/20))
                self.check_part_done(mark)
        elif part == 'distress':
            ship = self.check_ship()
            if ship and ship['acknowledged'] and cf['acked'] is None: cf['acked'] = now
            acked = 4 if cf['acked'] is not None and cf['acked']-cf['part_started'] <= 60 else 0
            reach = math.sqrt(sum(v*v for v in ship['object'][:3])) if ship else None
            if ship is None or (time.time() >= ship['lost_at'] and reach > 1500): self.check_part_done(acked)
            elif reach <= 1500: self.check_part_done(acked+(6 if time.time() < ship['lost_at'] else 0))
        elif part == 'dock' and elapsed > 600: self.check_part_done(0)
        cf = self.check_flight
        if not cf: return
        while cf['said'] and cf['said'][0][0] <= now: self.check_say(cf['said'].pop(0)[1])
        if (not cf['aside'] and flying and not cf['said'] and now-cf['varga_at'] >= self.CHECK_ASIDE_GAP
                and cf['asides'] and not self.p.licence['departed']):
            cf['aside'] = True
            self.herbert_card = dict(text=cf['asides'].pop(),face='speaking',who='herbert',until=time.monotonic()+HERBERT_CARD_SECONDS)
        # One card slot: once Herbert's card (an aside, a tutor line) is gone or timed out, her latest line comes back.
        card = self.herbert_card
        if (flying and cf['varga_card'] and (card is None or card.get('who') != 'varga')
                and (card is None or (card['until'] is not None and time.monotonic() >= card['until']))):
            self.herbert_card = dict(cf['varga_card'])

    def check_part_done(self, mark):
        """Mark the part under way; her word on it, then the next part (its brief a moment later), or the result."""
        cf = self.check_flight
        part = cf['part']
        cf['marks'][part] = max(0,min(licence.PART_MAX,int(mark)))
        following = licence.CHECK_PARTS.index(part)+1
        if following >= len(licence.CHECK_PARTS): return self.end_check_flight('done')
        self.check_say('part_good' if mark >= 7 else 'part_poor')
        part = cf['part'] = licence.CHECK_PARTS[following]
        cf['part_started'],cf['aside'] = cf['clock'],False
        cf['said'].append((cf['clock']+self.CHECK_BRIEF_DELAY,'brief_'+part))
        if part == 'beacon': self.check_place_beacon()
        elif part == 'distress': self.check_stage_distress()
        elif part == 'dock':
            self.check_remove_ship()   # left behind for the station service
            if self.nav == 'object' and self.nav_target and self.nav_target[0] is cf['beacon']: self.nav,self.nav_target = 'station',None

    def check_place_beacon(self):
        """The marker beacon: 6 km from the station, 60 degrees off its launch axis, the nav marker on it."""
        out = [-a for a in self.station_axis]   # out of port A, the way you launch
        side = [random.uniform(-1,1) for _ in range(3)]
        dot = sum(a*b for a,b in zip(side,out))
        side = unit_vector([a-dot*b for a,b in zip(side,out)]) if any(abs(a-dot*b) > 1e-6 for a,b in zip(side,out)) else [1.,0.,0.]
        angle = math.radians(self.CHECK_BEACON_OFF_AXIS)
        direction = [o*math.cos(angle)+v*math.sin(angle) for o,v in zip(out,side)]
        beacon = [c+d*self.CHECK_BEACON_RANGE for c,d in zip(self.station,direction)]
        self.check_flight['beacon'] = beacon
        self.nav,self.nav_target = 'object',(beacon,'BEACON')

    def check_stage_distress(self):
        """The staged distress call: a ship 3 km on from the beacon, calling on DSC now."""
        beacon = self.check_flight['beacon']
        self.spawn_distress()
        ahead = unit_vector([b-s for b,s in zip(beacon,self.station)])
        ship = self.disabled_ship
        ship['object'] = [b+a*self.CHECK_DISTRESS_BEYOND for b,a in zip(beacon,ahead)]
        ship['check'] = True

    def check_remove_ship(self):
        ship = self.check_ship()
        if ship is None: return
        if self.ship_target is ship['object']: self.ship_target = None
        self.disabled_ship = None

    def check_flight_docked(self, speed, slot):
        """Docked during the test: the dock part's mark (from leaving the distress ship), or, docked before it, the
        test ends here with the parts not flown at 0."""
        cf = self.check_flight
        if not cf: return
        if cf['part'] == 'dock':
            elapsed = cf['clock']-cf['part_started']
            if elapsed > 600: mark = 0
            else:
                mark = 10-math.ceil(max(0.,elapsed-300)/30)-(3 if speed > 20 else 0)
                if speed > DOCK_SPEED_LIMIT or slot > 14: mark = 1   # docked, but not inside her limits
                mark = max(1,mark)
            return self.check_part_done(mark)
        self.end_check_flight('done')

    def end_check_flight(self, reason, say=True):
        """End the test ('done': marked, the attempt stored and maybe the licence earned; 'aborted': a fail, nothing
        marked). The scene goes: the beacon, the staged ship, her untimed card. Nothing of it was ever saved."""
        cf,self.check_flight = self.check_flight,None
        if not cf: return
        if self.nav_target and self.nav_target[0] is cf['beacon']: self.nav,self.nav_target = 'station',None
        self.check_remove_ship()
        self.assist_spawn_timer = self.distress_delay()
        card = self.herbert_card
        if card and card.get('who') == 'varga' and card['until'] is None: self.herbert_card = None
        if reason == 'done':
            rec = self.p.licence
            passed = licence.finish_check(rec,{p:cf['marks'].get(p,0) for p in licence.CHECK_PARTS},time.time())
            if passed:
                # Saved even while the inbox settles (checkpoint() then saves nothing): put back until a save goes through.
                self.hold_licence(passed=True,check=json.loads(json.dumps(rec['check'])),last_attempt=rec['last_attempt'])
                self.save_licence()
            else: self.checkpoint()
            if say: self.varga_say('pass' if passed else 'fail')
            if passed: self.request_licence('issue')   # the pass is in the save first: unanswered, licence_sync() asks again
        elif say: self.varga_say('aborted')

    def herbert_departs(self):
        """Once the licence is issued, Herbert leaves with everything above the basics and leaves a note. It happens
        once: the departed flag is held with the other licence fields until a save goes through (save_licence puts
        the whole departure back on a copy that lost it), and a save without it means the next issue departs."""
        if self.p.licence['departed'] or (getattr(self,'licence_unsaved',None) or {}).get('departed'): return
        self.herbert_leave()
        self.hold_licence(departed=True,note_pending=True,lesson=None)
        self.save_licence()
        if self.session_mode() == 'market' and self.mode != 'launch_warning': self.herbert_note()
        else: self.notice('A note from Herbert is waiting at the station.')

    def herbert_leave(self):
        """His departure on the pilot as it is now: the basics left, what he took on his ledger line, his stage over."""
        p = self.p
        out = licence.departure(vars(p))
        for key,value in out['fields'].items(): setattr(p,key,value)
        p.book('herbert',-out['taken'])
        p.herbert['stage'] = 'gone'
        p.licence.update(departed=True,lesson=None)
        self.cloaked,self.jamming = False,0.   # the kit that did it has gone with him
        if self.check_flight is None: self.herbert_card = None

    def herbert_note(self, pages=None):
        """His note on his docked panel, a page at a time ("Got it" turns to the next; the comms log has it all).
        Opened when the pilot is on a docked screen with no panel up; then it is no longer pending."""
        if pages is None:
            if not self.p.licence['note_pending'] or self.herbert_panel is not None: return
            if self.session_mode() != 'market' or self.mode in ('launch_warning','prison') or getattr(self,'story',None): return
            # Cleared with a held save: a crash before any save goes through can show the note once more (accepted).
            pages = list(herbert.NOTE_LINES)
            for line in pages: self.comms.local('HERBERT',line,channel='direct')
            self.comms.mark_read()   # read on his panel
            self.hold_licence(note_pending=False)
            self.save_licence()
        self.herbert_show([pages[0]],herbert.NOTE_FACE)
        self.herbert_panel['more'] = list(pages[1:])

    # --- The Trade Dog Licence from the STA (the server): asked for on a pass, or on reconnecting ---
    LICENCE_RETRY = 60.   # seconds before asking again when the server couldn't be reached

    def licence_founder(self):
        """A Founder Member (let in during the alpha), as the STA last said this session. Not saved: the licence record's
        keys stay as older games expect, and the session's sync asks again."""
        return getattr(self,'_licence_founder',False)

    def licence_online(self):
        """A pilot on a server (reachable or not). A true offline save never gets a licence."""
        return getattr(self,'remote_save',None) is not None

    def licence_qr(self):
        """The card carries the riftdogs.com QR code only for a licence from the official server."""
        from startup import DEFAULT_SERVER
        remote = getattr(self,'remote_save',None)
        url = getattr(remote,'url',None) if remote is not None else None
        normal = lambda u: u.strip().rstrip('/').lower()
        return type(url) is str and normal(url) == normal(DEFAULT_SERVER)

    def licence_busy(self):
        return getattr(self,'licence_job',None) is not None

    def request_licence(self, action='issue'):
        """Ask the STA for the licence ('issue', idempotent), to change what it shows ('public'), or to re-read it
        ('refresh'), on a worker thread: the game never waits on the network, and since nothing is settled the
        uploads carry on. poll_licence() applies the answer on the game thread. Offline, nothing happens; asked
        while another request is out, it goes after that one. Returns True when a request started."""
        remote = getattr(self,'remote_save',None)
        if remote is None: return False
        if self.licence_busy():
            # One issue at a time (it ends in the departure); a queued issue is not replaced by a lesser request.
            if action == 'issue' and self.licence_job['action'] == 'issue': return False
            if getattr(self,'licence_queued',None) != 'issue': self.licence_queued = action
            return False
        public = dict(self.p.licence['public'])
        job = dict(action=action,done=threading.Event(),reply=None,error=None)
        def run():
            try: job['reply'] = remote.licence(action,public)
            except Exception as error: job['error'] = error   # any failure must still finish the job
            finally: job['done'].set()
        self.licence_job = job
        threading.Thread(target=run,name='licence',daemon=True).start()
        return True

    def licence_sync(self):
        """Once a session, after the first successful upload: issue a pass the server never answered (or whose
        departure never ran: issuing again returns the same licence), else send what the pilot chose to show, which
        also brings fresh stars. Nothing to ask for a pilot who hasn't passed."""
        rec = self.p.licence
        if rec['passed'] and (rec['number'] is None or not rec['departed']): return self.request_licence('issue')
        if rec['number'] is not None: return self.request_licence('public')
        return False

    def licence_set_public(self, public):
        """The pilot's Public/Private choices: saved now, and sent to the STA once the licence is issued (until
        then the issue carries them)."""
        rec = self.p.licence
        rec['public'] = {k:bool(public[k]) for k in licence.PUBLIC_FIELDS}
        self.checkpoint()
        if rec['number'] is not None: self.request_licence('public')

    def toggle_public(self, field):
        """The licence screen's Public/Private switch for one field (skills, check)."""
        public = dict(self.p.licence['public'])
        public[field] = not public[field]
        self.licence_set_public(public)

    def ask_herbert_lesson(self, skill):
        """Herbert's lesson for one of the four lesson skills, wherever the pilot is and whatever stage his first-trip
        guidance is at; local only. One at a time: asking for another replaces it. Refused once he has gone."""
        rec = self.p.licence
        if rec['departed']:
            self.message = 'Herbert has retired.'
            return
        if self.p.herbert['stage'] in ('offered','guiding'):
            self.message = "Herbert's busy with your first trip."
            return
        if skill not in licence.LESSON_SKILLS: return
        rec['lesson'] = skill
        self.checkpoint()
        self.herbert_say(herbert.lesson_lines(skill),asked=True)

    def licence_lessons(self):
        """The lesson skills Herbert can still teach: not yet shown, and only while he is aboard."""
        rec = self.p.licence
        if rec['departed']: return []
        return [s for s in licence.LESSON_SKILLS if rec['skills'].get(s) is None]

    def licence_rating(self):
        """The card's rating: five stars, filled to the STA's reputation; blank until the licence is issued."""
        stars = self.p.licence['stars']
        if self.p.licence['number'] is None or stars is None: return ''
        stars = max(0,min(5,stars))
        return '★'*stars+'☆'*(5-stars)

    def licence_booking(self):
        """(bookable, the line to show) for the check flight on the licence screen."""
        rec = self.p.licence
        if not self.licence_online() and not rec['passed']: return False,'Trade Dog Licence: online pilots only.'
        if rec['passed']:
            at = rec['check']['at'] if rec['check'] else None
            if rec['number'] is None: return False,'Check flight passed. Registering…'
            return False,'Check flight passed'+(f' {licence.sta_date(at)}.' if at is not None else '.')
        if self.check_flight: return False,'Your check flight is under way.'
        ok,reason = licence.can_book(rec,time.time())
        if not ok: return False,reason
        if self.session_mode() != 'market' or self.p.deep_space: return False,'Book the check flight docked.'
        return True,'Book check flight  B'

    def licence_book(self):
        ok,line = self.licence_booking()
        if ok: self.book_check_flight()
        else: self.message = line

    def licence_skill_rows(self):
        """The document's skill rows: (skill, y, the hint's lines under a skill not yet shown)."""
        rec,rows,y = self.p.licence,[],LICENCE_CARD[1]+28
        for s in licence.SKILLS:
            done = rec['skills'].get(s)
            under = [] if done else textwrap.wrap(licence.SKILL_HINTS[s],47)
            rows.append((s,y,under))
            y += 20*(1+len(under))+3
        return rows

    def draw_licence(self):
        d,rec = self.d,self.p.licence
        d.text(35,62,'VMS / TRADE DOG LICENCE',GOLD)
        self.draw_licence_card()
        # The document behind the card: the logbook's nine skills.
        x = LICENCE_DOC_X
        d.text(x,LICENCE_CARD[1],'LOGBOOK: NINE SKILLS',GOLD)
        for s,y,under in self.licence_skill_rows():
            done = rec['skills'].get(s)
            if done:   # a tick, drawn (not every monospace font has the glyph)
                d.line(x+2,y+11,x+6,y+15,GREEN); d.line(x+6,y+15,x+13,y+5,GREEN)
                d.line(x+2,y+12,x+6,y+16,GREEN); d.line(x+6,y+16,x+13,y+6,GREEN)
            else: d.text(x+2,y,'·',DIM)
            d.text(x+20,y,licence.SKILL_NAMES[s],CREAM if done else (160,225,213))
            d.text(x+240,y,f"{licence.sta_date(done['at'])} · {done['place'][:12]}" if done else 'not yet',GREEN if done else DIM)
            for i,line in enumerate(under): d.text(x+20,y+20*(i+1),line,DIM)
        # Under the card: the check flight, and what the pilot page shows.
        left,top = 35,LICENCE_CARD[1]+LICENCE_CARD[3]+12
        d.text(left,top,'CHECK FLIGHT',GOLD)
        ok,line = self.licence_booking()
        if not ok: d.text(left,top+26,line,CREAM if rec['passed'] else GOLD)
        if rec['number'] is not None and self.licence_qr():   # only an issued licence from the official server has a page
            d.text(left,top+142,'Choose which parts other pilots may see.',DIM)

    def licence_buttons(self):
        """The licence screen's buttons (drawn after the screen, like every screen's buttons)."""
        rec = self.p.licence
        top = LICENCE_CARD[1]+LICENCE_CARD[3]+12
        ok,line = self.licence_booking()
        if ok: self.mouse_button(35,top+22,260,line,ord('b'))
        word = lambda f: 'Public' if rec['public'][f] else 'Private'
        self.mouse_button(240,top+64,210,f'Skills: {word("skills")}  S',ord('s'))
        self.mouse_button(35,top+102,275,f'Check flight: {word("check")}  C',ord('c'))
        lessons = self.licence_lessons()
        for s,y,_ in self.licence_skill_rows():
            if s not in lessons: continue
            x = LICENCE_DOC_X+385   # to the content's right edge (x 1165)
            ask = lambda s=s: self.ask_herbert_lesson(s)
            ask.lesson = s
            self.d.rect(x,y-1,160,20,(55,125,135))
            self.d.text(x+6,y-1,'Ask Herbert'+('  A' if s == lessons[0] else ''),GREEN)
            self.mouse_row(x,y-1,160,20,ask)
        self.mouse_button(35,674,1000,'Return to VMS',action=self.mouse_back)

    def draw_licence_card(self):
        """The card, in the game's line style: cream, navy and the STA's steel blue. Unissued (or offline) it has
        the same layout with the values blank and UNREGISTERED across it. The QR code (the pilot's riftdogs.com
        page) stands where the photo would, only on a licence from the official server."""
        d,rec,p = self.d,self.p.licence,self.p
        x0,y0,w,h = LICENCE_CARD
        navy,cream = LICENCE_NAVY,LICENCE_CREAM
        number = rec['number'] if self.licence_online() else None
        d.fill(x0,y0,w,h,cream)
        d.rect(x0,y0,w,h,navy); d.rect(x0+3,y0+3,w-6,h-6,navy)
        # Header: RIFTDOGS, then the licence's name and its holder's trade.
        d.big_text(x0+15,y0+14,'RIFTDOGS',navy,2)
        d.line(x0+200,y0+16,x0+200,y0+56,navy)
        d.text(x0+212,y0+25,'TRADE DOG LICENCE',navy)
        sub = 'INDEPENDENT INTERSTELLAR TRADE OPERATOR'
        d.text(x0+(w-len(sub)*11)//2,y0+62,sub,navy)
        d.fill(x0+6,y0+87,w-12,4,LICENCE_ORANGE); d.fill(x0+6,y0+92,w-12,2,LICENCE_RED)
        # The photo's place: the QR code, dark modules navy on a cream square with its quiet zone.
        qx,qy = LICENCE_QR_AT
        m = LICENCE_QR_MODULE
        side = 37*m
        d.rect(qx-2,qy-2,side+4,side+4,navy)
        grid = None
        if number is not None and self.licence_qr():
            if getattr(self,'_licence_qr_cache',(None,None))[0] != number:
                self._licence_qr_cache = (number,qr.encode(licence.profile_url(number)))
            grid = self._licence_qr_cache[1]
        if grid:
            for r,row in enumerate(grid):
                for c,dark in enumerate(row):
                    if dark: d.fill(qx+(4+c)*m,qy+(4+r)*m,m,m,navy)
            d.text(qx+(side-12*11)//2,qy+side+6,'riftdogs.com',navy)
        else:
            d.big_text(qx+(side-66)//2,qy+(side-42)//2,'STA',STA_BLUE,2)
        # The rows, with the STA's blue panel (star and orbit) at their right.
        rx,ry,rw,rh = x0+178,y0+100,w-193,152
        cx,cy,r = rx+rw+120,ry+rh//2,200
        arc = [(cx-math.sqrt(r*r-(yy-cy)**2),yy) for yy in range(ry+1,ry+rh,12)]+[(cx-math.sqrt(r*r-(ry+rh-1-cy)**2),ry+rh-1)]
        d.polygon([(rx+rw-1,ry+1)]+arc+[(rx+rw-1,ry+rh-1)],STA_BLUE)
        sx,sy = rx+rw-58,ry+rh//2
        reach = lambda k: 8 if k%2 else 30 if k%4 else 44   # the four points (long up and down), the waist between
        star = [(sx+reach(k)*math.sin(k*math.pi/4),sy-reach(k)*math.cos(k*math.pi/4)) for k in range(8)]
        d.polygon(star,cream,(sx,sy))
        tilt = math.radians(-20)
        orbit = [(sx+46*math.cos(t)*math.cos(tilt)-14*math.sin(t)*math.sin(tilt),sy+46*math.cos(t)*math.sin(tilt)+14*math.sin(t)*math.cos(tilt))
                 for t in (i*math.pi/12 for i in range(25))]
        for (ax,ay),(bx,by) in zip(orbit,orbit[1:]): d.line(ax,ay,bx,by,cream)
        d.fill(int(orbit[15][0])-3,int(orbit[15][1])-3,6,6,cream)
        d.rect(rx,ry,rw,rh,navy)
        name = self.commander_name().upper()[:20]
        rows = [('LICENCE No.',number or ''),('ISSUED TO',name),('CALLSIGN',number or ''),('CLASS',licence.CLASS if number else ''),('RATING',None)]
        for i,(label,value) in enumerate(rows):
            y = ry+6+i*30
            d.text(rx+8,y,label,navy)
            if value: d.text(rx+142,y,value,navy)
            if i: d.line(rx+4,y-5,rx+rw-4,y-5,navy)
        rating = self.licence_rating() if number else ''
        for i,ch in enumerate(rating):   # drawn stars: not every monospace font has ★ and ☆
            px,py = rx+152+i*24,ry+6+4*30+10
            pts = [(px+(9 if k%2 == 0 else 4)*math.sin(k*math.pi/5),py-(9 if k%2 == 0 else 4)*math.cos(k*math.pi/5)) for k in range(10)]
            if ch == '★': d.polygon(pts,navy,(px,py))
            else:
                for a,b in zip(pts,pts[1:]+pts[:1]): d.line(*a,*b,navy)
        # Issued and expiry, in STA dates.
        by = ry+rh+8
        d.rect(rx,by,rw,52,navy); d.line(rx+rw//2,by,rx+rw//2,by+52,navy)
        issued = rec['issued'] if number else None
        d.text(rx+8,by+4,'ISSUED',navy); d.text(rx+rw//2+8,by+4,'EXPIRES',navy)
        if issued is not None:
            d.text(rx+8,by+26,licence.sta_date(issued),navy); d.text(rx+rw//2+8,by+26,licence.expires(issued),navy)
        # Footer: the STA's seal and line, then the card's stripes.
        fy = y0+h-60
        sealx,sealy = x0+46,fy+20
        ring = [(sealx+20*math.cos(t*math.pi/10),sealy+20*math.sin(t*math.pi/10)) for t in range(21)]
        for a,b in zip(ring,ring[1:]): d.line(*a,*b,navy)
        d.text(sealx-16,sealy-10,'STA',navy)
        d.text(x0+80,fy,'SOVEREIGN TRADE ASSEMBLY',navy)
        d.text(x0+80,fy+20,'COMMERCE · FREIGHT · SALVAGE · CHARTER',STA_BLUE)
        d.fill(x0+6,y0+h-15,w-12,4,LICENCE_ORANGE); d.fill(x0+6,y0+h-10,w-12,2,LICENCE_RED)
        if number is not None and self.licence_founder():
            # The Founder stamp, top right in the header: a red double border like the STA's own stamps.
            sw,sh = 100,48
            fx,fy0 = x0+w-sw-12,y0+10
            d.rect(fx,fy0,sw,sh,LICENCE_RED); d.rect(fx+3,fy0+3,sw-6,sh-6,LICENCE_RED)
            for dx in (0,1):   # twice, a pixel apart: the stamp's heavier ink
                d.text(fx+(sw-7*11)//2+dx,fy0+5,'FOUNDER',LICENCE_RED)
                d.text(fx+(sw-6*11)//2+dx,fy0+24,'MEMBER',LICENCE_RED)
        if number is None:
            word = 'UNREGISTERED'
            sw,sh = len(word)*33,63
            ux,uy = x0+(w-sw)//2,y0+150
            d.fill(ux-12,uy-6,sw+24,sh+12,cream)
            d.rect(ux-12,uy-6,sw+24,sh+12,LICENCE_RED); d.rect(ux-9,uy-3,sw+18,sh+6,LICENCE_RED)
            d.big_text(ux,uy,word,LICENCE_RED,3)

    def poll_licence(self):
        """Game thread, every frame: start the session's licence_sync() once an upload has reached the server (again
        after LICENCE_RETRY if the server then couldn't be reached), apply a finished request, and save an applied
        answer that couldn't be saved yet."""
        remote = getattr(self,'remote_save',None)
        if (remote is not None and not getattr(self,'licence_synced',False) and not self.licence_busy()
                and getattr(remote,'last_upload_ok',None) is True and time.monotonic() >= getattr(self,'licence_retry_at',0.)):
            self.licence_synced = True
            self.licence_sync()
        job = getattr(self,'licence_job',None)
        if job is not None and job['done'].is_set():
            self.licence_job = None
            self.apply_licence(job)
            queued,self.licence_queued = getattr(self,'licence_queued',None),None
            if queued and (queued != 'public' or self.p.licence['number'] is not None): self.request_licence(queued)
        if getattr(self,'licence_unsaved',None) is not None: self.save_licence()

    def apply_licence(self, job):
        from save_sync import Refused
        error,action = job['error'],job['action']
        if isinstance(error,Refused):
            self.message = error.message   # the server's words; the pilot stays as they were (passed, unregistered)
            return
        if error is not None:
            # Unreachable: the pass stays held in the save, and the sync asks again (later this session or the next).
            self.licence_synced,self.licence_retry_at = False,time.monotonic()+self.LICENCE_RETRY
            if action == 'issue': self.message = "STA unreachable. Pass kept; registered when you reconnect."
            return
        reply = job['reply']
        try:
            number,issued,stars,public = (reply[k] for k in ('number','issued','stars','public'))
            if type(number) is not str or not 0 < len(number) <= 32: raise ValueError('number')
            if type(issued) not in (int,float) or not math.isfinite(issued): raise ValueError('issued')
            if type(stars) is not int or not 0 <= stars <= 5: raise ValueError('stars')
            public = licence.clean_public(public)
            if public is None or any(type(v) is not bool for v in public.values()): raise ValueError('public')
        except (KeyError,TypeError,ValueError):
            self.message = "STA reply unreadable. Pass kept."
            return
        self._licence_founder = reply.get('founder') is True   # this session only: never in the save's record
        fields = dict(number=number,issued=float(issued),stars=stars)
        if getattr(self,'licence_queued',None) != 'public': fields['public'] = dict(public)   # a newer choice is on its way
        self.hold_licence(**fields)
        self.save_licence()
        if action == 'issue':
            self.licence_synced = True   # this session's sync has nothing left to issue
            if not self.p.licence['departed']: self.herbert_departs()

    def hold_licence(self, **fields):
        """Licence record fields that must reach the save (the pass, the STA's answer): kept until one does."""
        self.licence_unsaved = {**(getattr(self,'licence_unsaved',None) or {}),**fields}

    def save_licence(self):
        """Put the held fields (the pass, the STA's answer) in the record and save them. checkpoint() saves nothing
        while the inbox settles, and settling may adopt a server copy older than them, so they are kept and put back
        until a save has gone through. A copy without Herbert's departure gets it again (it was never saved)."""
        if self.licence_unsaved.get('departed') and not self.p.licence['departed']: self.herbert_leave()
        self.p.licence.update(self.licence_unsaved)
        if self.inbox_busy() or getattr(self,'_restoring',False): return
        self.checkpoint()
        self.licence_unsaved = None

    def finish_licence(self, timeout=10.):
        """Wait for an in-flight licence request and apply it (tests; the game itself never waits)."""
        deadline = time.monotonic()+timeout
        while self.licence_busy() and time.monotonic() < deadline:
            self.licence_job['done'].wait(max(0.,deadline-time.monotonic()))
            self.poll_licence()

    def herbert_event(self, name, **extra):
        self.herbert_say(self.tutor.event(name,self.herbert_context(**extra)))

    def herbert_resync(self):
        """Moved somewhere without flying there (a replacement ship, a salvage tow): his guidance follows. Docked with
        an empty hold, the trade is picked afresh for this station first."""
        if self.p.herbert['stage'] != 'guiding': return
        if self.session_mode() == 'market' and sum(self.p.cargo) == 0: self.herbert_plan()
        self.herbert_say(self.tutor.resync(self.herbert_context()),message_line=False)   # the recovery or tow notice stays

    def herbert_tick(self, dt):
        if self.mode in ('dead','intro'): return
        state = self.p.herbert
        if getattr(self,'herbert_resume',None) is not None:
            self.herbert_resume -= dt
            if self.herbert_resume <= 0:
                self.herbert_resume = None   # once per load
                if self.tutor.offering():
                    if self.mode == 'market' and self.herbert_panel is None: self.herbert_reopen_offer()
                else: self.herbert_say(self.tutor.reminder(self.herbert_context()))
        if (state['stage'] == 'guiding' and self.mode == 'flight' and not self.clearance_nudged and not self.p.deep_space
                and self.dock_clearance <= 0 and not self.docking_pending
                and math.sqrt(sum(v*v for v in self.station)) <= cockpit.CORRIDOR_RANGE):
            lines = self.tutor.clearance_now(self.herbert_context())
            if lines:
                self.clearance_nudged = True   # once a flight
                self.herbert_say(lines)
        if state['stage'] == 'waiting':
            if self.mode != 'market': return   # the countdown waits for the docked screen: never over another screen or in flight
            if state['since_intro'] is not None: self.herbert_plan()   # current on the tick that fires the call
        self.herbert_say(self.tutor.tick(dt,self.herbert_context()))

    def herbert_ring(self, asked=False):
        """The pilot is leaving (or asked for him) while his call is counting down: he calls now."""
        state = self.p.herbert
        if state['stage'] != 'waiting' or state['since_intro'] is None: return
        if asked and self.session_mode() != 'market':
            # Asked for while flying: there is no offer in flight (its choices live on the docked panel), so he says to
            # call him once docked, and the countdown carries on there. (Launching rings first, then declines.)
            return self.herbert_say(self.tutor.later(self.herbert_context()),asked=asked)
        self.herbert_plan()   # from this system's market, even on the way out
        self.herbert_say(self.tutor.ring(self.herbert_context()),asked=asked)

    def call_herbert(self):
        tutor = self.tutor
        if self.p.herbert['stage'] == 'waiting' and self.p.herbert['since_intro'] is not None: return self.herbert_ring(asked=True)
        if not tutor.can_call():
            self.message = "Herbert's off the radio."
            return
        if tutor.offering() and self.session_mode() == 'market': return self.herbert_reopen_offer()   # shown, not said again
        if self.p.herbert['stage'] != 'guiding' and self.session_mode() == 'market': self.herbert_plan()   # today's trade, not trip 1's
        self.herbert_say(tutor.call(self.herbert_context()),asked=True)

    def wave_herbert_off(self):
        if self.p.licence['lesson']:   # a lesson he was giving: that ends, his first-trip guidance is not touched
            self.p.licence['lesson'] = None
            if self.p.herbert['stage'] not in ('offered','guiding'):   # his first-trip offer or guidance on screen is left alone
                self.herbert_panel = self.herbert_pending = self.herbert_card = None
            self.checkpoint()
            return
        self.herbert_say(self.tutor.wave_off(),asked=True)   # the pilot's own choice, answered where they are

    def herbert_actions(self):
        """His buttons while he can be called: [(width, label, action)]."""
        if not self.tutor.can_call(): return []
        if self.p.herbert['stage'] == 'offered': return [(144,'Talk to Herbert',self.herbert_reopen_offer)]
        if self.p.herbert['stage'] == 'guiding':
            return [(216,'Herbert: say again',self.call_herbert),(144,'Wave him off',self.wave_herbert_off)]
        return [(144,'Call Herbert',self.call_herbert)]

    def draw_herbert_controls(self, x, y):
        """Pinned under the docked panel's divider while he can be called: returns the height they take."""
        actions = self.herbert_actions()
        for i,(w,label,action) in enumerate(actions): self.panel_button(x+10,y+28*i,w,label,action)
        return 28*len(actions)

    def poll_checkin(self):
        """Once a second: messages from Riftdogs that the check-in thread fetched go into the comms log."""
        client = getattr(self,'checkin',None)
        if client is None: return
        for notice in client.take_new_notices():
            important = bool(notice.get('important'))
            self.comms.local('RIFTDOGS',notice['text'],priority='urgency' if important else 'routine')
            if important: self.message = 'Message from Riftdogs: 5 reads.'
            self.notice_queue.append(dict(text=notice['text'],kind='notice',ref=dict(important=important,id=notice.get('id'))))

    def show_waiting_notice(self):
        """Pop up the next message from Riftdogs, one at a time: in the first minute after launch (not in a fight), or
        once docked. Never over another window, a hold screen, the report screen or typing."""
        if getattr(self,'story',None): return
        read = self.notices_read()
        self.notice_queue = [n for n in self.notice_queue if n['ref']['id'] not in read]   # closed on the start screen
        if not self.notice_queue: return
        if self.mode in HOLD_SCREENS or self.mode == 'feedback' or self.typing() or self.comms_typing_now(): return
        early = self.session_age < NOTICE_LAUNCH_WINDOW and not self.enemy
        if early or self.session_mode() == 'market':
            self.story = self.notice_queue.pop(0)
            if self.message == 'Message from Riftdogs: 5 reads.': self.message = ''   # it's on screen now

    def update_shared_presence(self):
        presence = getattr(self,'presence',None)
        if presence is None: return
        presence.offer(self.presence_state())
        snapshot = presence.snapshot
        nearby = {}
        if not self.p.deep_space:
            for player in snapshot['players']:
                if player['id'] == snapshot['you'] or player['system'] != self.p.system or player['mode'] != 'flight': continue
                if type(player.get('position')) is not list or len(player['position']) != 3: continue
                obj = self.other_players.get(player['id'],{}).get('object',[0.,0.,0.])
                obj[:] = [self.station[j]+sum(player['position'][axis]*self.world_basis[axis][j] for axis in range(3)) for j in range(3)]
                last = self.other_players.get(player['id'],{})
                facing,up = self.pilot_heading(player,last.get('world_facing'),last.get('world_up'))
                camera = lambda v: [sum(v[axis]*self.world_basis[axis][j] for axis in range(3)) for j in range(3)]
                nearby[player['id']] = dict(id=player['id'],name=player['name'],number=player.get('number'),object=obj,
                                            world_facing=facing,world_up=up,facing=camera(facing),up=camera(up))
        self.other_players = nearby

    @staticmethod
    def pilot_heading(player, last_facing=None, last_up=None):
        """An online pilot's (facing, up) in the world frame, as unit vectors. Facing: the one sent, else along its
        velocity if it moves faster than 1 m/s, else the last known, else world x. Up: the one sent, else the last
        known, else upright (world -y: screen-up before you have turned), made perpendicular to the facing. A
        malformed vector (from any server) counts as not sent."""
        def direction(v):
            if type(v) is not list or len(v) != 3 or any(type(c) not in (int,float) or not math.isfinite(c) for c in v): return None
            length = math.sqrt(sum(c*c for c in v))
            return [c/length for c in v] if .9 <= length <= 1.1 else None
        facing = direction(player.get('facing'))
        if facing is None:
            velocity = player.get('velocity')
            if type(velocity) is list and len(velocity) == 3 and all(type(c) in (int,float) and math.isfinite(c) for c in velocity):
                speed = math.sqrt(sum(c*c for c in velocity))
                if 1 < speed < math.inf: facing = [c/speed for c in velocity]
        facing = facing or last_facing or [1.,0.,0.]
        _,up,facing = ships.basis(facing,direction(player.get('up')) or last_up or [0.,-1.,0.])
        return list(facing),list(up)

    def player_label(self, obj):
        return next(('PLAYER '+self.player_tag(p) for p in self.other_players.values() if p['object'] is obj),None)

    def player_tag(self, other):
        """A nearby pilot's name and pilot number. Pilots are told apart by number (names are not unique)."""
        number = other.get('number')
        return f'{other["name"]} {number}' if comms_number(number) else other['name']

    def targeted_pilot(self):
        """The roster entry of the nearby pilot you have targeted, or None."""
        if self.ship_target is None: return None
        return next((o for o in self.other_players.values() if o['object'] is self.ship_target),None)

    # ---------- a pilot's public name history (Target page, comms contacts): looked up off-thread, cached for the session
    NAME_RETRY = 30.   # seconds before a failed lookup is asked again

    def pilot_history(self, number, name=None):
        """The cached lookup for a pilot number ({state: 'wait'|'ok'|'fail', reply}), starting one on a worker
        thread if there is none. `name` is the pilot's live name (presence, contacts): a lookup whose current name
        differs from it is asked again once for that name, since the pilot has renamed. Never waits; None offline."""
        remote = getattr(self,'remote_save',None)
        if remote is None or not comms_number(number): return None
        entry = self.name_cache.get(number)
        renamed = (entry is not None and entry['state'] == 'ok' and type(name) is str and name != entry['for']
                   and entry['reply'].get('name') != name)
        if entry is not None and not renamed and (entry['state'] != 'fail' or time.monotonic()-entry['at'] < self.NAME_RETRY): return entry
        entry = dict(state='wait',reply=None,at=time.monotonic(),done=threading.Event(),**{'for':name})
        self.name_cache[number] = entry
        def run():
            try:
                reply = remote.registry('lookup',number=number)
                if type(reply['history']) is not list: raise ValueError('history')
                entry['reply'],entry['state'] = reply,'ok'
            except Exception: entry['state'] = 'fail'   # any failure must still finish the job
            finally: entry['done'].set()
        threading.Thread(target=run,name='lookup',daemon=True).start()
        return entry

    def history_lines(self, number, rows, name=None, cols=None):
        """[(text, colour)] for a pilot's former names, at most `rows` lines: FORMERLY, each name with its dates
        (newest first), then +N more. Empty while the lookup is on its way or when there are none. `name`: as
        pilot_history. `cols`: the characters a line may hold; a long name gives way (with '...') so both dates stay."""
        entry = self.pilot_history(number,name)
        if entry is None or entry['state'] == 'wait': return []
        if entry['state'] == 'fail': return [('History not available.',DIM)]
        history = [h for h in entry['reply']['history'] if type(h) is dict and type(h.get('name')) is str and type(h.get('at')) in (int,float)]
        former = [(h['name'],h['at'],history[i]['at']) for i,h in enumerate(history[1:])]   # each ends where the next name began
        if not former or rows < 2: return []
        room = rows-1
        shown = former if len(former) <= room else former[:room-1]
        def line(n,a,b):
            dates = f'  {licence.sta_date(a)} – {licence.sta_date(b)}'
            if cols is not None and len(n)+len(dates) > cols: n = n[:max(1,cols-len(dates)-3)]+'...'
            return (n+dates,GREEN)
        lines = [('FORMERLY',GOLD)]+[line(n,a,b) for n,a,b in shown]
        if len(shown) < len(former): lines.append((f'+{len(former)-len(shown)} more',DIM))
        return lines

    def report_target_name(self):
        """Tell the operator a targeted pilot's name is a problem (the server limits how often)."""
        other,remote = self.targeted_pilot(),getattr(self,'remote_save',None)
        if other is None or not comms_number(other.get('number')): return
        if remote is None:
            self.message = 'Names are reported online.'
            return
        job = dict(done=threading.Event(),error=None)
        def run():
            try: remote.registry('report',number=other['number'])
            except Exception as error: job['error'] = error
            finally: job['done'].set()
        self.name_reports.append(job)
        threading.Thread(target=run,name='report',daemon=True).start()

    def poll_name_jobs(self):
        """Game thread, every frame: say how a name report went."""
        from save_sync import Refused
        for job in [j for j in self.name_reports if j['done'].is_set()]:
            self.name_reports.remove(job)
            error = job['error']
            if error is None: self.message = 'Name reported to the operator.'
            elif isinstance(error,Refused): self.message = error.message
            else: self.message = "The STA registry can't be reached. Try again."

    def finish_name_jobs(self, timeout=10.):
        """Wait for lookups and reports and apply them (tests; the game itself never waits)."""
        deadline = time.monotonic()+timeout
        for done in [e['done'] for e in self.name_cache.values() if e['state'] == 'wait']+[j['done'] for j in self.name_reports]:
            done.wait(max(0.,deadline-time.monotonic()))
        self.poll_name_jobs()

    @staticmethod
    def swept_ship_distance(start,end):
        direction = [b-a for a,b in zip(start,end)]
        length = sum(v*v for v in direction)
        fraction = max(0,min(1,-sum(a*b for a,b in zip(start,direction))/length)) if length else 0
        return math.sqrt(sum((a+fraction*b)**2 for a,b in zip(start,direction)))

    def ship_collisions(self,previous):
        if self.ship_collision_cooldown > 0: return
        for kind,obj,start in previous:
            if kind == 'enemy' and self.enemy is not obj: continue
            if kind == 'disabled' and (not self.disabled_ship or self.disabled_ship['object'] is not obj): continue
            if self.swept_ship_distance(start,obj[:3]) > 52: continue
            impact = min(85,max(10,abs(self.speed)*.45+10))
            self.damage(impact)
            normal = start if math.sqrt(sum(v*v for v in start)) > 1 else [0,0,1]
            length = math.sqrt(sum(v*v for v in normal))
            obj[:3] = [v/length*75 for v in normal]
            self.speed = -min(20,abs(self.speed)*.2)
            self.autodock = False
            self.ship_collision_cooldown = 1.5
            if kind == 'enemy':
                obj[3] -= impact/20
                if obj[3] <= 0: self.destroy_enemy()
            else:
                self.disabled_ship['hull'] -= impact
                if self.disabled_ship['hull'] <= 0:
                    if self.ship_target is obj: self.ship_target = None
                    self.disabled_ship = None
            self.message = 'SHIP COLLISION! Both damaged; reverse clear.'
            return

    def draw_alert(self):
        if not self.alert: return
        d = self.d
        bright = int(self.alert['elapsed']*4)%2 == 0
        color = GOLD if bright else (155,100,65)
        cockpit_view = self.mode in COCKPIT_MODES
        x,y,w = (cockpit.VIEW_CENTRE[0]-305,cockpit.VIEW[1]+60,610) if cockpit_view else (180,465,740)
        d.fill(x,y,w,100,(12,13,23))
        d.rect(x,y,w,100,color)
        d.text(x+15,y+7,'SHIP ANNOUNCEMENT',color)
        lines = textwrap.wrap(self.alert['text'],width=52 if cockpit_view else 64)
        for i,line in enumerate(lines[:3]): d.text(x+15,y+33+i*21,line,GREEN)

    def bank_transfer(self,deposit):
        amount = self.p.credits if deposit else self.p.bank_balance
        if self.bank_amount is not None: amount = min(amount,self.bank_amount)
        if amount <= 0: self.message = 'No credits to transfer.'; return
        self.p.credits += -amount if deposit else amount
        self.p.bank_balance += amount if deposit else -amount
        self.p.log_money('out' if deposit else 'in','Bank deposit' if deposit else 'Bank withdrawal',amount)
        self.message = f'{amount:.2f} credits '+('deposited.' if deposit else 'withdrawn.')
        self.save()

    def choose_bank_amount(self, amount):
        self.bank_amount,self.bank_custom = amount,None

    def set_custom_bank_amount(self):
        amount = int(self.bank_custom or 0)
        self.bank_custom = None
        if amount <= 0: self.message = 'Minimum 1 credit.'; return
        self.bank_amount = amount
        self.message = f'Amount {amount} cr. D deposit, W withdraw.'

    def storage_capacity(self):
        bay = self.p.storage[self.p.system]
        return 100 if bay['owned'] else 40 if bay['rented_until'] > time.time() else 0

    def buy_storage(self,rent):
        bay = self.p.storage[self.p.system]
        if bay['owned']: self.message = 'You own this bay.'; return
        cost = 50 if rent else 750
        if self.p.spend(cost,'Bay rental' if rent else 'Bay purchase') is None: self.message = f'Bay {"rental" if rent else "purchase"} costs {cost} cr.'; return
        self.p.book('running',-cost)
        if rent: bay['rented_until'] = max(time.time(),bay['rented_until'])+7*86400
        else: bay['owned'] = True
        self.message = '40-crate bay rented for seven real days.' if rent else '100-crate station bay purchased.'
        self.save()

    def transfer_storage(self,store):
        bay = self.p.storage[self.p.system]
        index = self.selected
        if store:
            if sum(bay['cargo']) >= self.storage_capacity(): self.message = 'Bay full or expired. Rent, renew or buy.'; return
            if self.p.cargo[index] <= 0: self.message = 'None aboard to store.'; return
            if bay['cargo'][index] == 0: bay['paid'][index] = 0
            bay['paid'][index] += self.p.remove_cargo(index)
            bay['cargo'][index] += 1
        else:
            if bay['cargo'][index] <= 0: self.message = 'None in this bay.'; return
            if sum(self.p.cargo) >= self.p.capacity: self.message = 'Ship hold full.'; return
            share = bay['paid'][index] if bay['cargo'][index] == 1 else bay['paid'][index]//bay['cargo'][index]
            bay['cargo'][index] -= 1
            bay['paid'][index] = 0 if bay['cargo'][index] == 0 else bay['paid'][index]-share
            self.p.add_cargo(index,1,share)
        self.message = f'1 crate {GOODS[index]} '+('stored at '+SYSTEMS[self.p.system][0]+'.' if store else 'retrieved to ship.')
        self.save()

    def recover_destroyed_pilot(self):
        self.report_contraband(lost=True)
        fee = min(100,self.p.bank_balance)
        p = self.p
        prices = {key:cost for key,_,cost,_,_ in EQUIPMENT}
        gear = sum(prices.get(key,0) for key in p.equipment)+p.missiles*prices['missile']+p.mines*prices['mine']
        p.bank_balance -= fee
        lost = p.credits+p.clear_cargo()+gear+fee
        p.book('destroyed',-round(lost))
        p.book('deaths')
        carried = p.credits
        self.p.credits = 0
        p.log_money('out','Ship destroyed',carried)
        p.log_money('out','Recovery fee',fee)
        self.p.equipment = []
        self.p.laser = 'pulse'
        self.p.missiles = self.p.mines = 0
        self.p.fuel,self.p.hull,self.p.maintenance,self.p.flights_since_service = TANK,100,0.,0
        destination = min((i for i in range(8) if self.station_allows(i)),key=lambda i:galactic_distance(self.p.position,coordinates(i)))
        self.arrive(coordinates(destination),destination)
        self.dock_clearance = 120
        self.dock(tell_herbert=False)   # a replacement ship is not a trip
        self.message = f'New starter ship. Bank fee {fee:.2f} cr; stored cargo kept.'
        self.herbert_resync()

    def draw_bank(self):
        d,p = self.d,self.p
        bay = p.storage[p.system]
        d.text(35,85,'BANK / '+SYSTEMS[p.system][0].upper()+' STORAGE',GOLD)
        d.text(35,130,'COMMODITY                SHIP   STATION BAY')
        for i,name in enumerate(GOODS):
            d.text(35,172+i*30,('> ' if i == self.selected else '  ')+name,GOLD if i == self.selected else GREEN)
            d.text(320,172+i*30,str(p.cargo[i]))
            d.text(440,172+i*30,str(bay['cargo'][i]))
        d.text(720,135,f'Wallet {p.credits:.2f} cr')
        d.text(720,175,f'Bank   {p.bank_balance:.2f} cr',GOLD)
        if self.bank_custom is not None:
            self.text_cursor(720,215,'Amount: '+self.bank_custom); d.text(720+(len(self.bank_custom)+8)*11+16,215,'cr',GOLD)
            d.text(720,420,'Type an amount, then ENTER.')
        else: d.text(720,215,'Transfer: '+('ALL' if self.bank_amount is None else str(self.bank_amount))+' cr')
        d.text(35,490,'Bay: '+('OWNED' if bay['owned'] else 'RENTED' if self.storage_capacity() else 'NONE / RENT EXPIRED'))
        d.text(35,530,f'Stored {sum(bay["cargo"])}/{crates(self.storage_capacity())}. Rent 40 crates: 50 cr / 7 real days. Buy 100 crates: 750 cr.')
        d.text(35,570,'Expired rentals keep cargo: retrieve only, renew to store.')
        d.text(35,608,'Bank and bay are safe if your ship is lost.')

    def launch_warnings(self):
        warnings = []
        w = self.p.waypoint
        distance = galactic_distance(self.p.position,w['position']) if w else 0
        required = self.jump_fuel_to(w)+(LOCAL_TRIP_METRES*THRUST_FUEL_PER_METRE*self.p.mass_factor if distance > .001 else 0) if w else 0
        if self.p.fuel < 1 or required > self.p.fuel:
            warnings.append(f'Insufficient fuel reserve: aboard {litres(self.p.fuel)}; planned trip {litres(required)}.')
        if w:
            system = w['system']
            if system is None: warnings.append('Destination is deep space: no station.')
            elif self.station_hostilities[system] and self.station_overwhelmed(system):
                warnings.append(f'{SYSTEMS[system][0]} is hostile: station lasers may fire.')
            elif self.arrest_pending(system):
                reason = 'station hostility' if self.station_hostilities[system] else f'wanted status / {self.p.fine} cr fines'
                warnings.append(f'{SYSTEMS[system][0]} will ARREST you on docking: {reason}.')
            elif not self.station_allows(system):
                reason = 'station hostility' if self.station_hostilities[system] else f'wanted status / {self.p.fine} cr fines'
                warnings.append(f'{SYSTEMS[system][0]} will REFUSE docking: {reason}.')
        return warnings

    def request_launch(self):
        self.herbert_ring()
        if self.p.fine and PROFILES[self.p.system][0] not in ('Lawless','Wartorn'):
            self.message = f'STATION CONTROL: no launch until your {self.p.fine} cr fine is paid (3, F).'; self.radio('STATION CONTROL','safety')
            return
        if self.launch_warnings():
            self.launch_return = self.mode
            self.mode = 'launch_warning'
            self.keys.clear()
            self.alert = None
            self.message = 'Departure warning. Check fuel and destination.'
        else: self.request_departure()

    def salvage_terms(self, percent):
        """A percentage of cash AND cargo units; round up, never take more aboard."""
        rate = percent/100
        cash = min(self.p.credits,math.ceil(self.p.credits*rate))
        total = min(sum(self.p.cargo),math.ceil(sum(self.p.cargo)*rate))
        amounts = [math.floor(n*rate) for n in self.p.cargo]
        left = total-sum(amounts)
        order = sorted(range(len(GOODS)),key=lambda i:(-(self.p.cargo[i]*rate-amounts[i]),i))
        for i in order:
            if left and amounts[i] < self.p.cargo[i]:
                amounts[i] += 1
                left -= 1
        return dict(credits=cash,cargo=amounts,tonnes=total)

    def open_distress(self):
        if self.mode not in ('flight','cruise'): return
        if self.rescue_cooldown > 0:
            self.message = f'Rescue channel cooling down: {math.ceil(self.rescue_cooldown)}s.'
            return
        if self.mode == 'cruise':
            self.arrive(self.p.position,None)
            self.message = 'Cruise stopped for distress call.'
        covered = not self.p.deep_space and self.station_allows() and math.sqrt(sum(v*v for v in self.station)) <= 5000
        destination = self.p.system if covered else min((i for i in range(8) if self.station_allows(i)),key=lambda i:galactic_distance(self.p.position,coordinates(i)))
        if covered:
            offers = [dict(name='Galactic Recovery Accord',percent=25,counters=0)]
        else:
            offers = [dict(name=name,percent=random.randint(low,high),counters=0) for name,low,high in
                      [('Hullbridge Haulage',45,60),('Drift Crow Salvage',50,65),('Freewake Guild',35,55)]]
        self.rescue = dict(covered=covered,destination=destination,offers=offers,selected=0)
        self.rescue_cooldown = 60
        self.cloaked = False
        self.autodock = False
        self.jump_charge = None
        self.keys.clear()
        self.mode = 'distress'
        self.message = 'Distress call answered. Check the claim.'

    def negotiate_rescue(self):
        if not self.rescue or self.rescue['covered']:
            self.message = 'Recovery Accord rate: fixed 25%.'
            return
        offer = self.rescue['offers'][self.rescue['selected']]
        if offer['counters'] >= 2:
            self.message = offer['name']+': these are our final terms.'
            return
        offer['counters'] += 1
        offer['percent'] = max(25,offer['percent']-random.randint(4,10))
        self.message = f'{offer["name"]} revised claim: {offer["percent"]}%. A accepts; N counters; R refuses.'

    def accept_rescue(self):
        if self.mode != 'distress' or not self.rescue: return
        self.end_check_flight('aborted')   # a salvage tow ends the test
        contract = self.rescue
        offer = contract['offers'][contract['selected']]
        fee = self.salvage_terms(offer['percent'])
        # One settlement, before changing location; further keypresses cannot pay twice.
        self.rescue = None
        self.p.credits -= fee['credits']
        self.p.log_money('out','Salvage fee',fee['credits'])
        cargo_cost = sum(self.p.remove_cargo(good,fee_n) for good,fee_n in enumerate(fee['cargo']))
        self.p.book('rescue',-(fee['credits']+cargo_cost))
        self.arrive(coordinates(contract['destination']),contract['destination'])
        self.p.fuel = TANK
        self.p.hull = max(25,self.p.hull)
        self.dock_clearance = 120
        self.dock()
        self.message = f'Rescued to {SYSTEMS[self.p.system][0]}. Salvage: {fee["credits"]:.2f} cr + {crates(fee["tonnes"])}. Fuel full; saved.'
        self.herbert_resync()

    def draw_launch_warning(self):
        d,p = self.d,self.p
        d.text(45,100,'CHECK BEFORE DEPARTURE',RED)
        lines = []
        for warning in self.launch_warnings(): lines.extend(textwrap.wrap(warning,85))
        lines += ['',f'Full fuel refill: {p.fuel_cost()} cr. Wallet: {p.credits:.2f} cr.',
                  'Fuel does not lift a docking refusal.',
                  '', 'F buy fuel. L launch anyway.',
                  'Cancel stays docked. 1 map. ESC saves and closes.']
        for i,line in enumerate(lines): d.text(45,155+i*35,line,RED if i < len(self.launch_warnings()) else GREEN)

    def draw_distress(self):
        d,p = self.d,self.p
        contract = self.rescue
        d.text(40,85,'DISTRESS / RECOVERY OFFERS',GOLD)
        d.text(40,125,'Station coverage: '+('YES / regulated 25% claim' if contract['covered'] else 'NO / independent salvagers'))
        for i,offer in enumerate(contract['offers']):
            d.text(40,175+i*38,f'{">" if i == contract["selected"] else " "} {offer["name"]}: {offer["percent"]}% of credits AND cargo',GOLD if i == contract['selected'] else GREEN)
        offer = contract['offers'][contract['selected']]
        fee = self.salvage_terms(offer['percent'])
        d.text(40,315,f'Exact claim: {fee["credits"]:.2f} cr + {crates(fee["tonnes"])}.',GOLD)
        goods = ', '.join(f'{crates(n)} {GOODS[i]}' for i,n in enumerate(fee['cargo']) if n)
        if goods:
            for i in range(0,len(goods),86): d.text(40,355+(i//86)*27,goods[i:i+86])
        else: d.text(40,355,'No cargo to claim. Rescue still comes.')
        d.text(40,440,'Tow destination: '+SYSTEMS[contract['destination']][0])
        d.text(40,478,'Includes full fuel and hull patched to 25%.')
        d.text(40,516,'Equipment kept. Customs still apply.')
        d.text(40,570,'UP/DOWN choose. A accept.')
        d.text(40,608,'N counter (twice, private offers). R refuse, no payment. ESC saves and closes.')
        d.text(40,650,'Calls have a 60s cooldown.')

    def station_overwhelmed(self, system=None):
        system = self.p.system if system is None else system
        return self.p.station_police_defeated[system] >= STATION_POLICE_CAPACITY

    def refresh_station_hostility(self):
        now = time.time()
        near = None if self.p.deep_space or math.sqrt(sum(v*v for v in self.station)) > 10000 else self.p.system
        for system,hostile in enumerate(self.station_hostilities):
            if not hostile: continue
            if not self.station_hostile_until[system] or system == near:
                self.station_hostile_until[system] = now+HOSTILITY_COOLDOWN_SECONDS
            elif now >= self.station_hostile_until[system]:
                self.station_hostilities[system] = False
                self.station_hostile_until[system] = 0.
                if system == self.p.system and self.enemy_kind == 'police' and self.enemy_police_system == system:
                    self.enemy = self.enemy_model = self.enemy_facing = self.enemy_up = self.ship_target = self.enemy_police_system = None
                self.message = SYSTEMS[system][0]+': station no longer hostile. Fines still apply.'

    def hostility_label(self, system):
        self.refresh_station_hostility()
        if not self.station_hostilities[system]: return ''
        if not self.p.deep_space and self.p.system == system and math.sqrt(sum(v*v for v in self.station)) <= 10000:
            return 'hostile: leave area'
        return f'hostile: {max(0,math.ceil((self.station_hostile_until[system]-time.time())/60))}m'

    def wanted_level(self):
        self.refresh_station_hostility()
        return min(5,sum(self.p.fine >= n for n in WANTED_FINES)+sum(map(bool,self.station_hostilities)))

    def commander_name(self):
        # Online, the STA registry's name (or 'Pilot RD-xxxx' before one is chosen); offline, the name you chose.
        remote = getattr(self,'remote_save',None)
        card = getattr(self,'pilot_card',None)
        if remote is not None and card is not None: return card['name'] or f'Pilot {card["number"]}'
        return self.p.name or (remote and remote.player_name) or 'Unnamed'

    def online_named(self):
        """Online with a card that has a name: one chosen, renamed or reset (an unnamed card has no history)."""
        card = getattr(self,'pilot_card',None)
        return getattr(self,'remote_save',None) is not None and card is not None and bool(card['history']) and card['name'] is not None

    def registry_busy(self):
        return getattr(self,'registry_job',None) is not None

    def request_registry(self, action, **body):
        """Ask the STA registry on a worker thread ('me' for your card, 'choose' for a first name): the game never
        waits on the network. poll_registry() applies the answer on the game thread. One request at a time."""
        remote = getattr(self,'remote_save',None)
        if remote is None or self.registry_busy(): return False
        job = dict(action=action,done=threading.Event(),reply=None,error=None)
        def run():
            try: job['reply'] = remote.registry(action,**body)
            except Exception as error: job['error'] = error   # any failure must still finish the job
            finally: job['done'].set()
        self.registry_job = job
        threading.Thread(target=run,name='registry',daemon=True).start()
        return True

    # Never over the cockpit, a screen waiting for an answer, or one being typed in.
    CHOOSE_NAME_BLOCKED = COCKPIT_MODES+HOLD_SCREENS+('choose_name','registry','feedback','notes','redeem','rename','menu')

    def poll_registry(self):
        """Game thread, every frame: fetch your card once a session, apply a finished request, and open the name
        screen for an unnamed pilot once a session, when nothing more urgent is showing (Back leaves it; Menu,
        Commander name says where to go)."""
        self.poll_name_jobs()
        if getattr(self,'remote_save',None) is None: return
        if not self.registry_fetched and not self.registry_busy():
            self.registry_fetched = True
            self.request_registry('me')
        job = self.registry_job
        if job is not None and job['done'].is_set():
            self.registry_job = None
            self.apply_registry(job)
        if self.registry_refresh and not self.registry_busy():
            self.registry_refresh = False
            self.request_registry('me')
        card = self.pilot_card
        if (card is not None and not self.choose_name_offered and not self.online_named()
                and self.mode not in self.CHOOSE_NAME_BLOCKED and not getattr(self,'check_flight',None)):
            self.choose_name_offered = True
            self.choose_name_return,self.mode = self.mode,'choose_name'
            self.choose_name_text = ''
            self.keys.clear()
            self.release_mouse()
            self.alert = None

    def apply_registry(self, job):
        from save_sync import Refused
        error,action = job['error'],job['action']
        if job.get('stale'): return   # a card asked for before a rename: a fresh one is on its way
        unreachable = "The STA registry can't be reached. Try again."
        if action == 'me':
            if error is None: self.set_pilot_card(job['reply'])
            elif self.mode == 'choose_name': self.message = unreachable   # a refetch after choosing: ENTER asks again
            return   # no card at the start: play carries on, nothing is asked
        if isinstance(error,Refused):
            self.message = error.message
            if error.status == 403: self.request_registry('me')   # already named: the card says so, and closes the screen
        elif error is not None: self.message = unreachable
        else: self.request_registry('me')   # chosen: the card says so, and closes the screen

    def set_pilot_card(self, reply):
        """A card from the registry. The names table is authoritative: the save's name follows it (choose and the
        operator's reset change the server copy without a new revision, so a stale name must never go back up)."""
        try:
            number,name,history = reply['number'],reply['name'],reply['history']
            if type(number) is not str or not 0 < len(number) <= 32: raise ValueError('number')
            if name is not None and type(name) is not str: raise ValueError('name')
            if type(history) is not list: raise ValueError('history')
        except (KeyError,TypeError,ValueError): return
        self.pilot_card = dict(reply)
        named = self.online_named()
        self.p.name = name if named else f'Pilot {number}'
        if named and self.mode == 'choose_name': self.mode = self.choose_name_return
        self.checkpoint()

    def finish_choose_name(self):
        if self.registry_busy(): return
        try: name = names.clean(self.choose_name_text)
        except ValueError as error:
            self.message = str(error)
            return
        self.choose_name_text = name
        if self.request_registry('choose',name=name): self.message = 'Registering your name...'

    def finish_registry(self, timeout=10.):
        """Wait for in-flight registry requests and apply them (tests; the game itself never waits)."""
        deadline = time.monotonic()+timeout
        while self.registry_busy() and time.monotonic() < deadline:
            self.registry_job['done'].wait(max(0.,deadline-time.monotonic()))
            self.poll_registry()

    # ---------- the STA registry (VMS, then N): docked and online, a rename is 500 cr cash, once a week ----------
    REGISTRY_OFFLINE = 'Names register online. Offline: Menu, Skipper name.'
    REGISTRY_DOCK = 'Dock to register a name.'

    def registry_online(self):
        return getattr(self,'remote_save',None) is not None and self.session_mode() == 'market' and not self.p.deep_space

    def open_registry(self):
        if getattr(self,'remote_save',None) is None:
            self.message = self.REGISTRY_OFFLINE
            return
        if not self.registry_online():
            self.message = self.REGISTRY_DOCK
            return
        self.mode = 'registry'
        request = self.rename_request
        self.registry_text = request['name'] if request else ''
        self.text_selection_all = False
        self.swallow_text = 'n'   # the N that opened it is not typed into the field
        self.keys.clear()
        self.release_mouse()
        self.alert = None
        self.refresh_card()

    def refresh_card(self):
        """Fetch your card again: now, or as soon as the registry is free. A card fetch already on its way may
        predate a rename, so it is dropped."""
        job = self.registry_job
        if job is not None and job['action'] == 'me': job['stale'] = True
        if not self.request_registry('me'): self.registry_refresh = True

    def next_rename_at(self):
        """When the week since your last rename is up, if it isn't yet (else None)."""
        at = (self.pilot_card or {}).get('next_rename')
        return at if type(at) in (int,float) and at > time.time() else None

    def registry_button_label(self):
        if self.pilot_card is not None and not self.online_named(): return 'Register name (free)'
        return f'Register name, {names.RENAME_FEE} cr'

    def submit_registry(self):
        """ENTER on the registry screen. An unnamed pilot's first name is free ('choose'). A rename goes to the
        server like a payment code: the save uploads first, one request id until a clear answer (so a lost reply
        is never charged twice), and the reply is mirrored exactly."""
        if self.inbox_blocks_input(): return
        try: name = names.clean(self.registry_text)
        except ValueError as error:
            self.message = str(error)
            return
        self.registry_text = name
        card = self.pilot_card
        if card is None or not self.online_named():
            if self.registry_busy(): self.message = 'Asking the STA registry...'
            elif card is None:
                self.message = "The STA registry can't be reached. Try again."
                self.refresh_card()
            elif self.request_registry('choose',name=name): self.message = 'Registering your name...'
            return
        if not self.registry_online():
            self.message = self.REGISTRY_DOCK
            return
        request = self.rename_request
        if request is None:
            soon = self.next_rename_at()
            if name == card['name']: self.message = 'That is already your name.'; return
            if soon is not None: self.message = f'Next rename from {licence.sta_date(soon)}.'; return
            if self.p.credits < names.RENAME_FEE: self.message = f'{names.RENAME_FEE} cr in cash needed.'; return
            request = self.rename_request = dict(name=name,request_id=secrets.token_hex(16))
        elif name != request['name']:
            self.registry_text = request['name']
            self.message = f"Finishing rename to {request['name']} first. ENTER sends it."
            return
        self.start_rename(request)

    def start_rename(self, request, retried=False):
        self.start_pay_job('rename','/v1/registry',dict(action='rename',name=request['name'],request_id=request['request_id']),retried=retried)

    def rename_failed(self, job, error):
        """A rename with no reply to mirror (call() has already released uploads)."""
        from save_sync import Conflict, Refused
        request = self.rename_request
        if isinstance(error,Refused):
            self.message = error.message
            # A 400, 403 or 404 comes after the server's replay check: a clear no, so the next attempt is new.
            if error.status in (400,403,404): self.rename_request = None
            self.refresh_card()   # 'Next rename from...' and the like: the card shows why
            return
        if isinstance(error,Conflict):
            # The server's save had moved on: take it, then ask once more against it (the same request id).
            self.surface_rolled_back(resume=False)
            if not job['retried'] and request is not None and self.registry_online():
                self.start_rename(request,retried=True)
                return
            self.message = "Records changed. Try again; no double charge."
            return
        # No clear answer. If the server had settled, call() has fetched its save: adopt it, then ask again with
        # the same request id, which replays a rename that landed rather than charging again.
        self.surface_rolled_back(resume=False)
        if not job['retried'] and request is not None and self.registry_online():
            self.start_rename(request,retried=True)
            return
        self.message = "No answer from the STA registry. ENTER retries; you won't be charged twice."

    def mirror_rename(self, job):
        """Apply the rename exactly as the server settled it (the fee, under 'STA registry', at the server's time)
        and take the new name, then save and let uploads go. A reply that can't be mirrored takes the server copy."""
        reply,remote = job['reply'],self.remote_save
        self.rename_request = None   # answered: the server has it, whatever happens here
        try:
            if type(reply) is not dict: raise TypeError('reply')
            name,at = reply['name'],reply['at']
            if type(name) is not str or names.clean(name) != name: raise ValueError('name')
            if type(at) not in (int,float) or at != at: raise ValueError('at')
            if apply_settlement(self.p,reply['applied'],'STA registry',at) != reply['applied']: raise ValueError('diverged')
        except (KeyError,TypeError,ValueError):
            self.start_inbox_job('resync',remote.resync)
            self.refresh_card()
            return
        self.p.name = name
        card = self.pilot_card
        if card is not None:
            history = [entry for entry in card['history'] if not (type(entry) is dict and entry.get('at') == at and entry.get('how') == 'renamed')]
            self.pilot_card = dict(card,name=name,history=[dict(name=name,at=at,how='renamed')]+history,next_rename=at+names.RENAME_WAIT)
        self.registry_text = ''
        self.message = f'Registered: you are now {name}. {names.RENAME_FEE} cr paid.'
        self.refresh_card()
        self.checkpoint()   # the mirrored save is offered while uploads are still held...
        remote.release()    # ...so the first upload after the rename carries it

    def draw_registry(self):
        d,card = self.d,self.pilot_card
        d.text(35,85,'STA REGISTRY',GOLD)
        if card is None: d.text(45,130,'Fetching your card...')
        else:
            d.text(45,130,f"Pilot number: {card['number']}")
            d.text(45,165,f"Name: {card['name']}")
            d.text(45,210,'HISTORY',GOLD)
            rows = [entry for entry in card['history'] if type(entry) is dict and type(entry.get('at')) in (int,float)][:5]
            if not rows: d.text(45,245,'No name registered yet.',(135,175,185))
            for i,entry in enumerate(rows):
                d.text(45,245+i*28,f"{licence.sta_date(entry['at'])}  {str(entry.get('name',''))[:24]}  ({str(entry.get('how',''))[:8]})")
        d.rect(35,380,BOX_W,60,GREEN)
        if self.text_selection_all and self.text_selection_mode == 'registry': d.fill(40,385,max(20,len(self.registry_text)*11+20),42,(20,65,70))
        self.text_cursor(45,400,self.registry_text)
        d.text(45,505,f'Up to {names.MAX_LEN} letters, numbers, spaces, - or \'.')
        if card is not None and not self.online_named():
            d.text(45,540,'ENTER registers it. First name free.')
        else:
            d.text(45,540,f'ENTER renames: {names.RENAME_FEE} cr cash, once a week.')
            soon = self.next_rename_at()
            if soon is not None: d.text(45,575,f'Next rename from {licence.sta_date(soon)}',GOLD)
        d.text(45,615,'Back: VMS. ESC saves and closes.')

    def station_allows(self, system=None):
        self.refresh_station_hostility()
        system = self.p.system if system is None else system
        return self.station_overwhelmed(system) or not self.station_hostilities[system] and (self.p.fine < 100 or PROFILES[system][0] in ('Lawless','Wartorn'))

    def arrest_pending(self, system=None):
        # Lawful stations let a wanted pilot dock, but only to surrender.
        system = self.p.system if system is None else system
        self.refresh_station_hostility()
        return PROFILES[system][0] not in ('Lawless','Wartorn') and (self.station_hostilities[system] or self.p.fine >= 100)

    def docking_permitted(self, system=None):
        return self.station_allows(system) or self.arrest_pending(system)

    def arrest(self):
        system,now = self.p.system,time.time()
        police = self.p.station_police_defeated[system]
        days = police+int(self.station_hostilities[system])
        self.report_contraband(lost=True)
        seized = sum(self.p.cargo[i] for i in ILLEGAL)
        seized_cost = self.p.clear_cargo(ILLEGAL)
        fine = self.p.fine
        paid = min(fine,int(self.p.credits))
        self.p.credits -= paid
        from_bank = min(fine-paid,int(self.p.bank_balance))
        self.p.bank_balance -= from_bank
        self.p.book('fines',-(seized_cost+paid+from_bank))
        self.p.log_money('out','Fines (arrest)',paid)
        self.p.log_money('out','Fines from bank',from_bank)
        unpaid = fine-paid-from_bank
        days = min(PRISON_MAX_DAYS,days+math.ceil(unpaid/250))
        self.p.fine = 0
        self.station_hostilities[system] = False
        self.station_hostile_until[system] = 0.
        self.p.station_police_remaining[system] = STATION_POLICE_CAPACITY
        self.p.station_police_defeated[system] = 0
        self.enemy = self.enemy_model = self.enemy_facing = self.enemy_up = self.ship_target = self.enemy_police_system = None
        self.surrendering = False
        settled = f'{paid+from_bank} cr fines collected'+(f', {unpaid} cr unpaid' if unpaid else '')+(f', {crates(seized)} of contraband seized' if seized else '')
        if not days:
            self.mode = 'market'
            self.message = f'ARRESTED on docking: {settled}. Released with a caution.'
        else:
            self.p.prison = dict(system=system,days=days,start=now,release_at=now+days*PRISON_DAY_SECONDS,bribe_day=-1,work_day=-1)
            self.mode = 'prison'
            self.message = f'ARRESTED: {settled}. {days} day{"s" if days > 1 else ""} in the cells.'
        self.checkpoint()

    def prison_day(self):
        return int((time.time()-self.p.prison['start'])//PRISON_DAY_SECONDS)

    def update_prison(self):
        if self.p.prison and time.time() >= self.p.prison['release_at']:
            self.p.prison = None
            self.mode = 'market'
            self.message = 'Sentence served. Clean record here.'
            self.checkpoint()

    def prison_work(self):
        j = self.p.prison
        if j['work_day'] == self.prison_day():
            self.message = 'Already worked today. Next shift tomorrow.'
            return
        j['work_day'] = self.prison_day()
        j['release_at'] = max(time.time(),j['release_at']-PRISON_WORK_SECONDS)
        self.message = 'Shift done: 30 minutes off your sentence.'
        self.checkpoint()
        self.update_prison()

    def prison_bribe(self):
        j = self.p.prison
        if j['bribe_day'] == self.prison_day():
            self.message = 'No more deals today.'
            return
        if self.p.credits >= PRISON_BRIBE: self.p.credits -= PRISON_BRIBE; self.p.book('fines',-PRISON_BRIBE); paid = f'{PRISON_BRIBE} cr'; self.p.log_money('out','Prison bribe',PRISON_BRIBE)
        elif self.p.crymto >= PRISON_BRIBE: self.p.crymto -= PRISON_BRIBE; paid = f'{PRISON_BRIBE} Crymto'; self.p.log_money('out','Prison bribe',PRISON_BRIBE,'CYM')
        else:
            self.message = f'A bribe needs {PRISON_BRIBE} credits or {PRISON_BRIBE} Crymto.'
            return
        j['bribe_day'] = self.prison_day()
        if random.random() >= .1:
            self.message = f'The guard took {paid}. Still locked up.'
            self.checkpoint()
            return
        self.p.prison = None
        self.mode = 'market'
        self.p.fine += 500
        self.request_departure()
        self.station_hostile('Prisoner escape in progress.')
        self.message = f'ESCAPE! {paid} opened a hangar door. Launch now: station hostile, fine {self.p.fine} cr.'

    def draw_prison(self):
        d,j = self.d,self.p.prison
        left = max(0,j['release_at']-time.time())
        d.text(35,85,'STATION CELLS / '+SYSTEMS[j['system']][0].upper(),RED)
        d.text(45,150,f'Sentence: {j["days"]} day{"s" if j["days"] > 1 else ""} (1 day = 1 hour, even with the game closed).')
        d.text(45,190,f'Release in {int(left//3600)}h {int(left%3600//60):02d}m {int(left%60):02d}s.',GOLD)
        today = self.prison_day()
        d.text(45,260,'W  Work: 30 minutes off, once a day.'+('  (done today)' if j['work_day'] == today else ''))
        d.text(45,300,f'B  Bribe: {PRISON_BRIBE} cr or {PRISON_BRIBE} Crymto, 1 in 10 chance, once a day.'+('  (tried today)' if j['bribe_day'] == today else ''))
        d.text(45,340,'Escape: station hostile, +500 cr fine.')
        d.text(45,410,'Ship, bank and stored cargo are safe.')

    def request_departure(self):
        self.departure_remaining = 2.
        self.mode = 'departure'
        self.keys.clear()
        self.message = 'Requesting departure clearance…'

    def request_docking(self):
        if self.p.deep_space or math.sqrt(sum(v*v for v in self.station)) > 10000:
            self.message = 'No station in radio range (10,000m).'
        elif not self.docking_permitted():
            self.dock_clearance = 0
            self.docking_pending = 0
            self.message = 'Docking refused: hostile or wanted.'
        elif self.station_hostilities[self.p.system] and not self.surrendering:
            if self.can_settle(): self.settle_with_police()
            else: self.surrender()
        elif self.dock_clearance > 0:
            self.message = f'Clearance valid {math.ceil(self.dock_clearance)}s.'
        else:
            self.docking_pending = 2.
            self.message = 'Docking clearance requested…'
            self.comms.local('YOU',f'{SYSTEMS[self.p.system][0]} Control, this is {self.comms_callsign()}, request docking, over.')
            self.check_flight_radio()

    def station_hostile(self, reason):
        if self.p.deep_space: return
        self.minor_offence = None
        if not self.station_hostilities[self.p.system]:
            self.p.fine += 150
        self.station_hostilities[self.p.system] = True
        self.station_hostile_until[self.p.system] = time.time()+HOSTILITY_COOLDOWN_SECONDS
        self.dock_clearance = self.docking_pending = 0.
        self.autodock = self.course_assist = False
        self.message = 'STATION DEFENCE: '+reason+' Docking revoked; police coming!'; self.radio('STATION CONTROL','urgency')
        self.checkpoint()

    def can_settle(self):
        """Flying too close is the only offence, and you have not fired on the police: they take a fine by radio."""
        police = self.enemy_kind == 'police' and self.enemy is not None
        return (not self.p.deep_space and type(self.minor_offence) is int and self.minor_offence == self.p.system
                and self.station_hostilities[self.p.system] and not (police and self.enemy[3] < ENEMY_STRENGTH['police']))

    def settle_with_police(self):
        cost = self.p.fine
        if self.p.spend(cost,'Fine (police)') is None:
            self.surrender()
            self.message = f'POLICE: you cannot pay the {cost} cr fine. Surrender accepted: dock to be arrested.'; self.radio('POLICE','safety')
            return
        self.p.book('fines',-cost)
        self.p.fine = 0
        system = self.p.system
        if self.enemy_kind == 'police' and self.enemy is not None:
            if self.enemy_police_system is not None:
                self.p.station_police_remaining[self.enemy_police_system] = min(STATION_POLICE_CAPACITY,self.p.station_police_remaining[self.enemy_police_system]+1)
            self.enemy = self.enemy_model = self.enemy_facing = self.enemy_up = self.ship_target = self.enemy_police_system = None
        self.station_hostilities[system] = False
        self.station_hostile_until[system] = 0.
        self.minor_offence = None
        self.security_elapsed,self.security_warning,self.security_dispatch = 0.,0,0.
        self.station_laser_warning,self.station_laser_timer = False,15.
        self.dock_clearance,self.docking_pending = 120,0
        self.message = f'POLICE: {cost} cr fine paid. Cleared to dock.'; self.radio('POLICE')
        self.alert = None
        self.checkpoint()

    def surrender(self):
        self.surrendering = True
        if self.enemy_kind == 'police' and self.enemy is not None:
            # The police ship returns to the station reserve; it was not defeated.
            if self.enemy_police_system is not None:
                system = self.enemy_police_system
                self.p.station_police_remaining[system] = min(STATION_POLICE_CAPACITY,self.p.station_police_remaining[system]+1)
            self.enemy = self.enemy_model = self.enemy_facing = self.enemy_up = self.ship_target = self.enemy_police_system = None
        self.station_laser_warning,self.station_laser_timer = False,15.
        self.dock_clearance,self.docking_pending = 120,0
        self.message = 'SURRENDER ACCEPTED: dock to be arrested. Firing or leaving cancels it.'; self.radio('POLICE','safety')
        self.checkpoint()

    def cancel_surrender(self, reason):
        if not self.surrendering: return
        self.surrendering = False
        self.dock_clearance = 0
        self.security_dispatch = 0
        self.message = f'SURRENDER VOID: {reason} Police response resumes!'; self.radio('POLICE','urgency')
        self.alert = dict(text=self.message,remaining=5.,elapsed=0.)

    def beacons(self):
        return VIEW['beacons'] if VIEW and VIEW.get('beacons') else []

    def jump_fuel_to(self, waypoint):
        """Hyperspace fuel to a waypoint: a beacon at the destination world, or at the world you're leaving, saves 10%."""
        import council
        source = None if self.p.deep_space else self.p.system
        if waypoint.get('system') is not None: return jump_fuel(self.p.position,waypoint['system'],self.beacons(),source)
        cost = hyperspace_cost(galactic_distance(self.p.position,waypoint['position']))
        return cost*(1-council.BEACON_SAVING) if source in self.beacons() else cost

    def systems_in_range(self, fuel=None):
        fuel = self.p.fuel if fuel is None else fuel
        return [j for j in range(len(SYSTEMS)) if j != self.p.system and self.jump_fuel_to(dict(position=coordinates(j),system=j)) <= fuel]

    def best_sale_in_range(self, good):
        """Highest sale price for a commodity among systems a full tank reaches.

        Measured on a full tank, not the fuel aboard: you dock straight after a jump
        with the tank nearly empty, and you can refuel here before leaving."""
        offers = [(quote(j,good,False),j) for j in self.systems_in_range(FUEL_CAPACITY)]
        return max(offers) if offers else None

    def in_patrol_zone(self):
        if self.p.deep_space or PROFILES[self.p.system][0] in ('Lawless','Wartorn') or self.station_hostilities[self.p.system]: return False
        return math.sqrt(sum(v*v for v in self.station)) <= PATROL_RADIUS

    def station_struck(self):
        if self.station_hostilities[self.p.system]: return
        now = time.time()
        if now-self.station_strike_at > STRAY_SHOT_RESET: self.station_strikes = 0
        self.station_strikes += 1
        self.station_strike_at = now
        if self.station_strikes > STRAY_SHOT_LIMIT:
            self.station_hostile('Repeated fire on station.')
            self.update_station_security(0)
            return
        self.p.fine += STRAY_SHOT_FINE
        left = STRAY_SHOT_LIMIT-self.station_strikes
        self.message = (f'STATION CONTROL: stray fire hit our hull! {STRAY_SHOT_FINE} cr fine. Cease fire'
                        +(f' - {left} more hit{"s" if left > 1 else ""} and police launch.' if left else ' NOW - next hit launches police.')
                        +'')
        self.radio('STATION CONTROL','safety')
        self.alert = dict(text=self.message,remaining=5.,elapsed=0.)
        self.checkpoint()

    def dispatch_station_police(self):
        if self.p.deep_space or self.enemy is not None or self.p.station_police_remaining[self.p.system] <= 0: return False
        self.p.station_police_remaining[self.p.system] -= 1
        self.enemy_kind = 'police'
        self.enemy_police_system = self.p.system
        self.enemy = [self.station[0]+90,self.station[1]+50,max(300.,self.station[2]-150),10,0.]
        self.dress_enemy()
        self.security_dispatch = 15.
        remaining = self.p.station_police_remaining[self.p.system]
        self.message = f'STATION POLICE launched. Station reserve: {remaining}/{STATION_POLICE_CAPACITY}.'; self.radio('STATION CONTROL','safety',f'Police launched. Station reserve: {remaining}/{STATION_POLICE_CAPACITY}.')
        self.checkpoint()
        return True

    def update_station_security(self, dt):
        if self.p.deep_space: return
        self.security_dispatch = max(0,self.security_dispatch-dt)
        if self.surrendering and math.sqrt(sum(v*v for v in self.station)) > 10000:
            self.cancel_surrender('you left the station area.')
        if self.station_hostilities[self.p.system]:
            if self.surrendering: return
            self.update_station_lasers(dt)
            if self.enemy is None and self.security_dispatch <= 0:
                self.dispatch_station_police()
            return
        x,y,z = self.station
        restricted = -100 < z < 800 and math.hypot(x,y) < 200 and (self.speed > 0 or z < 150)
        if self.dock_clearance > 0 or not restricted:
            self.security_elapsed = 0.
            self.security_warning = 0
            return
        self.security_elapsed += dt
        if not self.security_warning:
            self.security_warning = 1
            self.message = f'STATION WARNING: no clearance! R requests docking, or leave. Police in {SECURITY_GRACE}s.'; self.radio('STATION CONTROL','safety')
        if self.security_elapsed >= SECURITY_GRACE-8 and self.security_warning == 1:
            self.security_warning = 2
            self.message = 'FINAL STATION WARNING: R for clearance, or leave! Police in 8s.'; self.radio('STATION CONTROL','urgency')
        if self.security_elapsed >= SECURITY_GRACE:
            self.station_hostile('Unauthorised docking approach.')
            self.minor_offence = self.p.system
            self.message += ' R: pay the fine by radio.'

    def update_station_lasers(self, dt):
        if not self.station_overwhelmed() or math.sqrt(sum(v*v for v in self.station)) > 2500:
            self.station_laser_warning = False
            self.station_laser_firing = False
            self.station_laser_timer = 15.
            return
        if not self.station_laser_warning:
            self.station_laser_warning = True
            self.station_laser_firing = False
            self.station_laser_timer = 15.
            self.message = 'STATION WARNING: dock or go beyond 2500m in 15s, or station lasers fire!'; self.radio('STATION CONTROL','urgency')
            return
        self.station_laser_timer -= dt
        if self.station_laser_timer <= 0:
            self.station_laser_timer += 2.
            self.enemy_shot = dict(position=self.station[:],kind='station',remaining=.35)
            self.damage(12)
            self.message = 'STATION DEFENCE: station lasers firing. Dock or withdraw!'
            if not self.station_laser_firing: self.radio('STATION CONTROL','urgency')
            self.station_laser_firing = True

    def breakdown_risk(self, next_flight=False):
        flights = self.p.flights_since_service + int(next_flight)
        wear = self.p.maintenance + (self.p.departure_wear() if next_flight else 0)
        if flights < 5 and self.p.hull >= 80: return 0.
        return min(.65,flights*.003+wear*.002+(100-self.p.hull)*.003)

    def read_engineering_ledger(self):
        path = SAVE.parent/f'engineering-{self.p.commander_id}.json'
        try:
            data = json.loads(path.read_text())
            failures,ready = data['failures'],data['ready_at']
            if type(failures) is not int or not 0 <= failures <= 20: return
            if type(ready) not in (int,float) or not math.isfinite(ready) or ready < 0: return
            self.p.engineering_failures,self.p.engineering_ready_at = failures,ready
        except (OSError,ValueError,KeyError,TypeError): pass

    def write_engineering_ledger(self):
        path = SAVE.parent/f'engineering-{self.p.commander_id}.json'
        try:
            path.parent.mkdir(parents=True,exist_ok=True)
            temp = path.with_suffix('.tmp')
            temp.write_text(json.dumps(dict(failures=self.p.engineering_failures,ready_at=self.p.engineering_ready_at)))
            temp.replace(path)
            return True
        except OSError as error:
            self.message = 'Could not persist repair cooldown: '+str(error)
            return False

    def engineering_chance(self, other=False):
        condition = self.disabled_ship['hull'] if other and self.disabled_ship else self.p.hull
        return max(.05,min(.85,.2+self.p.engineering_level*.12+min(.05,self.p.workshop_xp*.0005)-(100-condition)*.001))

    def train_engineering(self):
        if self.engineering_location() not in ('market','outfit'):
            self.message = 'Train while docked.'
            return
        if self.p.engineering_level >= 5:
            self.message = 'Engineering level 5: training complete.'
            return
        cost = [200,400,800,1600,3200][self.p.engineering_level]
        if self.p.spend(cost,'Engineering') is None:
            self.message = f'Next course: {cost} cr.'
            return
        self.p.book('equipment',-cost)
        self.p.engineering_level += 1
        self.message = f'Engineering trained to level {self.p.engineering_level}.'
        self.save()

    def attempt_engineering(self, other=False):
        if self.engineering_location() != 'flight':
            self.message = 'Docked: use station repairs.'
            return
        if self.p.engineering_ready_at > time.time():
            self.message = f'Repair cooldown: {math.ceil((self.p.engineering_ready_at-time.time())/60)} minutes remaining.'
            return
        if self.enemy:
            self.message = 'No repairs with a hostile near.'
            return
        if other:
            if not self.disabled_ship or self.ship_target is not self.disabled_ship['object']:
                self.message = 'Select a disabled ship first.'
                return
            if math.sqrt(sum(v*v for v in self.disabled_ship['object'])) > 350 or abs(self.speed) > 30:
                self.message = 'Get within 350m, speed 30 or less.'
                return
        elif not self.broken_down and self.p.hull >= 100 and self.p.maintenance <= 0:
            self.message = 'No repair needed.'
            return
        if self.p.spend(15,'Repair parts') is None:
            self.message = 'Repairs need 15 credits of parts. Distress: Ctrl+E.'
            return
        self.p.book('running',-15)
        if random.random() < self.engineering_chance(other):
            self.p.engineering_failures = 0
            self.p.engineering_ready_at = 0
            if other:
                reward = 60+self.p.engineering_level*15
                self.p.earn(reward,'Repair assist','jobs')
                self.disabled_ship = None
                self.ship_target = None
                self.assist_spawn_timer = self.distress_delay()
                self.message = f'Repaired. The rescued crew paid {reward} credits.'
                self.p.licence['rescues'] += 1
                self.licence_skill('rescue')
            else:
                self.broken_down = False
                self.breakdown_in = None
                self.p.hull = min(100,self.p.hull+20+self.p.engineering_level*8)
                self.p.maintenance = max(0,self.p.maintenance-15-self.p.engineering_level*5)
                self.message = 'Field repair done. Service at a station soon.'
            self.write_engineering_ledger()
        else:
            self.p.engineering_failures = min(20,self.p.engineering_failures+1)
            minutes = 30*2**(self.p.engineering_failures-1)
            self.p.engineering_ready_at = time.time()+minutes*60
            if self.write_engineering_ledger():
                self.message = f'Repair failed. Retry in {minutes} min. Distress: 6.'

    def draw_engineering(self):
        d,p = self.d,self.p
        cost = [200,400,800,1600,3200][p.engineering_level] if p.engineering_level < 5 else None
        cooldown = max(0,math.ceil((p.engineering_ready_at-time.time())/60))
        lines = ['ENGINEERING / LEVEL '+str(p.engineering_level),
                 f'Credits {p.credits:.2f}. Next course: {str(cost)+" cr" if cost is not None else "maximum level"}.',
                 f'Hull {p.hull:.0f}%. Maintenance wear {p.maintenance:.1f}/100.',
                 f'Flights since service: {p.flights_since_service}. Next departure risk: {self.breakdown_risk(True)*100:.1f}%.',
                 'Engine state: '+('BROKEN DOWN' if self.broken_down else 'operational'),
                 f'Field repair chance: {self.engineering_chance()*100:.0f}%. Parts: 15 cr.',
                 f'Cooldown: {cooldown} min.',
                 'Failures wait 30, 60, 120... minutes.',
                 (f'Selected disabled ship: {self.engineering_chance(True)*100:.0f}% repair chance.' if self.disabled_ship and self.ship_target is self.disabled_ship['object'] else 'Select a disabled ship to see its chance.'), 'T train (docked). R field repair (flight).',
                 'H help a disabled ship: within 350m, speed 30 or less. Pays credits.',
                 'Station repair (R) clears hull, wear and flight count.',
                 '', 'BACKSPACE back. Distress: 6 in the cockpit.']
        for i,line in enumerate(lines): d.text(35,85+i*34,line,GOLD if i==0 else GREEN)

    def customs_chance(self, system):
        """Customs search: 55% at a fully policed lawful world, less where the Council funds fewer police; none at lawless ones."""
        import council
        if PROFILES[system][0] in ('Lawless','Wartorn'): return 0.
        if not VIEW or not VIEW.get('safety'): return council.CUSTOMS_SEARCH
        return council.CUSTOMS_SEARCH*VIEW['safety'][system]/council.SAFEST

    def report_contraband(self, lost=0, delivered=None):
        """Tell the shared market about contraband lost on the way here (all aboard) or delivered (good, tonnes)."""
        if not self.market_client: return
        if delivered: self.market_client.report_smuggling(self.p.system,delivered[0],delivered=delivered[1]); return
        for good in ILLEGAL:
            if self.p.cargo[good]: self.market_client.report_smuggling(self.p.system,good,lost=self.p.cargo[good])

    def inspect_cargo(self):
        self.customs_checked = True
        if PROFILES[self.p.system][0] in ('Lawless','Wartorn'): return ''
        count = sum(self.p.cargo[i] for i in ILLEGAL)
        if count and random.random() < self.customs_chance(self.p.system):
            self.report_contraband(lost=True)
            self.p.book('fines',-self.p.clear_cargo(ILLEGAL))
            self.p.fine += count*25
            return f' Customs seized {crates(count)} of contraband; fine {count*25} cr.'
        return ''

    def dock(self, tell_herbert=True):
        if self.p.deep_space: return
        self.end_trading_visit()
        if not self.docking_permitted():
            self.message = 'Docking refused: wanted status.'
            return
        at_slot = (abs(self.speed),abs(math.degrees(self.slot_error()))) if self.check_flight else None   # for Varga's marks
        arrest = self.arrest_pending()
        inspection = self.inspect_cargo() if not self.customs_checked and not arrest else ''
        self.mode = 'market'
        self.herbert_card = None   # the flight card goes on docking
        self.shield = 100
        self.speed = 0
        self.autodock = False
        self.keys.clear()
        self.cloaked = False
        self.message = ('Docked.' + inspection) if inspection else 'Docked. 2 VMS, 3 Money, 1 Nav.'
        if solar_flare() and not inspection: self.message = 'Docked. BEST SALE: no signal (solar flare).'
        if arrest: self.arrest()
        self.sale_profit,self.sale_pending = 0,False
        if tell_herbert and self.mode == 'market': self.herbert_event('docked')
        self.save()
        if self.mode == 'market': self.collect_inbox()
        if at_slot: self.check_flight_docked(*at_slot)

    CONTACTING = 'Contacting station…'

    def inbox_busy(self):
        return getattr(self,'inbox_job',None) is not None

    def collect_inbox(self):
        """Online and docked: ask the server to settle the inbox (refunds and payments), on a worker
        thread so the game never waits on the network. poll_inbox() mirrors the reply on the game thread.
        The save is uploaded first (RemoteSave.call), and until the mirror is applied uploads are held, local
        saves pause and docked actions wait ('Contacting station…'), so the mirror meets exactly the state the
        server settled. Offline, already asking, or with the server known unreachable, nothing happens: the
        inbox waits for a later docking."""
        remote = getattr(self,'remote_save',None)
        if remote is None or getattr(remote,'conflicted',False) or self.inbox_busy(): return
        if getattr(remote,'last_upload_ok',None) is False: return
        self.checkpoint()
        self.start_inbox_job('collect',lambda: remote.call('/v1/inbox/collect',{},hold=True))
        self.inbox_job['before'] = self.message
        self.message = self.CONTACTING

    def start_inbox_job(self, kind, work):
        job = dict(kind=kind,done=threading.Event(),reply=None,error=None)
        def run():
            try: job['reply'] = work()
            except Exception as error: job['error'] = error   # any failure must still finish the job
            finally: job['done'].set()
        self.inbox_job = job
        threading.Thread(target=run,name='inbox',daemon=True).start()

    def poll_inbox(self):
        """Game thread, every frame: once the worker has its answer, mirror it (or adopt the server copy)."""
        job = getattr(self,'inbox_job',None)
        if job is None or not job['done'].is_set(): return
        self.inbox_job = None
        remote = self.remote_save
        from save_sync import Conflict, Refused
        before = job.get('before','')
        if job['kind'] == 'resync':
            if job['reply'] is not True:
                # The diverged state must not upload over the settled save: stop syncing ("reconnect to resolve").
                remote.conflicted = True
                remote.status = 'Server: could not fetch the settled save; reconnect to resolve'
                self.message = "Couldn't fetch station records. Progress kept here."
            remote.release()
            self.surface_rolled_back()
            return
        error = job['error']
        if error is not None:   # call() has already released uploads
            if self.message == self.CONTACTING: self.message = before
            if job['kind'] in ('pay_create','pay_redeem'): return self.payment_failed(job,error)
            if job['kind'] == 'rename': return self.rename_failed(job,error)
            if isinstance(error,Conflict): self.surface_rolled_back()
            elif isinstance(error,Refused): self.message = error.message
            return
        if job['kind'] in ('pay_create','pay_redeem'): return self.mirror_payment(job)
        if job['kind'] == 'rename': return self.mirror_rename(job)
        texts = []
        try:
            for item in job['reply']['items']:
                if type(item['at']) not in (int,float) or type(item['ledger']) is not str: raise ValueError('settlement')
                # The mirror checks itself: a local state that differs from the server's would clamp differently.
                if apply_settlement(self.p,item['applied'],item['ledger'],item['at']) != item['applied']: raise ValueError('diverged')
                texts.append(str(item['text'])[:300])
        except (KeyError,TypeError,ValueError):
            # The server settled something this game can't mirror exactly: take the server's copy rather than
            # diverge. Uploads stay held until it arrives.
            self.start_inbox_job('resync',remote.resync)
            return
        if texts: self.message = ' '.join(texts)
        elif self.message == self.CONTACTING: self.message = before
        self.checkpoint()   # the mirrored save is offered while uploads are still held...
        remote.release()    # ...so the first upload after the settlement carries it

    def finish_inbox(self, timeout=15.):
        """Wait for an in-flight inbox job (quitting must not save over a settlement it hasn't mirrored)."""
        deadline = time.monotonic()+timeout
        while self.inbox_busy() and time.monotonic() < deadline:
            self.inbox_job['done'].wait(max(0.,deadline-time.monotonic()))
            self.poll_inbox()

    def inbox_blocks_input(self):
        if not self.inbox_busy(): return False
        self.message = self.CONTACTING
        return True

    def station_kind(self):
        """The station type of the current system ('hub', 'industrial', 'research' or 'frontier')."""
        s = self.p.system
        return stations.station_type(PROFILES[s][0], TECH[s], SYSTEMS[s][1])

    def active_port(self):
        """The nearer port, 'A' or 'B': the one docking, the Docking page and autodock use."""
        return stations.nearer_port(self.station, self.station_axis)

    def docking_port(self):
        """(name, port, offset) for the nearer port: its camera-relative centre and outward vector, and the
        camera in the port's frame (x along the slot's long side, y across it, z the distance out in front).
        The vectors are the un-rolled flight frame that `project` rolls, so the spin is the station's own angle."""
        name = self.active_port()
        port = stations.ports(self.station, self.station_axis)[name]
        return name, port, stations.port_offset(self.station, self.station_axis, self.station_angle, name)

    def approach_box(self):
        """The approach box's four corners (camera-relative, un-rolled; the first edge a long side), or None: only
        in flight, in front of the active port and within APPROACH_BOX_RANGE of it, with the Docking page's
        condition on (station control range or clearance)."""
        if self.mode != 'flight' or self.p.deep_space or not self.middle_conditions()['docking']: return None
        name,port,(_,_,out) = self.docking_port()
        if out <= 0 or sum(v*v for v in port['position']) > APPROACH_BOX_RANGE**2: return None
        z = 0. if name == 'A' else stations.LENGTH
        hx,hy = APPROACH_BOX_HALF
        return [list(stations.to_view((x,y,z),self.station,self.station_axis,self.station_angle))
                for x,y in ((-hx,-hy),(hx,-hy),(hx,hy),(-hx,hy))]

    def slot_angle(self):
        """The angle of the slot's long side as it lies across the (un-rolled) view; head on to port A it is
        station_angle."""
        ex = stations.to_view((1., 0., 0.), (0., 0., 0.), self.station_axis, self.station_angle)
        return math.atan2(ex[1], ex[0])

    def slot_error(self):
        # The slot's long side against the ship's roll: head on to port A, today's station_angle - roll.
        # A rectangular slot has the same orientation after half a turn.
        return (self.slot_angle() - self.roll + math.pi/2) % math.pi - math.pi/2

    def docking_safe(self):
        _,port,(x,y,_) = self.docking_port()
        # Today's check, unchanged: the port's centre, as seen from the nose and turned with the slot, inside
        # the slot. It keeps the nose on the port (no docking while flying sideways down the axis).
        px,py,_ = port['position']
        c,s = math.cos(self.slot_angle()),math.sin(self.slot_angle())
        ahead = abs(px*c+py*s) <= stations.SLOT_HALF_LONG and abs(-px*s+py*c) <= stations.SLOT_HALF_SHORT
        # And the new one: on the port's own axis, within its approach cone.
        return (ahead and abs(x) <= stations.SLOT_HALF_LONG and abs(y) <= stations.SLOT_HALF_SHORT
                and stations.approach_angle(port) <= stations.APPROACH_CONE + 1e-12
                and 0 < self.speed <= DOCK_SPEED_LIMIT and abs(self.slot_error()) <= DOCK_ROLL_TOLERANCE + 1e-12
                and not (self.enemy and not getattr(self,'pirate_held',False)) and self.dock_clearance > 0 and self.docking_permitted())

    def port_readout(self):
        """The nearer port's approach numbers for the Docking page."""
        name,port,_ = self.docking_port()
        # Where the ship sits against the port's axis: `along` it (metres out in front) and `across` it (signed by
        # which side of the axis it is on, as seen on screen).
        to_camera = [-v for v in port['position']]
        along = sum(a*b for a,b in zip(to_camera,port['outward']))
        side = [c-along*o for c,o in zip(to_camera,port['outward'])]
        across = math.hypot(*side)*(1 if side[0]+1e-3*side[1] >= 0 else -1)
        return dict(port=name,along=along,across=across,range=math.sqrt(sum(v*v for v in port['position'])),
                    align_deg=math.degrees(stations.approach_angle(port)),
                    roll_deg=math.degrees(self.slot_error()),
                    speed=self.speed, limit=DOCK_SPEED_LIMIT, clearance=self.dock_clearance)

    def damage(self, amount):
        absorbed = min(self.shield, amount)
        self.shield -= absorbed
        self.p.hull = max(0, self.p.hull - (amount-absorbed))
        self.flash = 0.15
        if self.p.hull <= 0:
            self.mode = 'dead'
            self.autodock = False
        if amount >= 1: self.checkpoint()

    def hail_disabled_ship(self):
        ship = self.disabled_ship
        if not ship: self.message = 'No disabled ship (gold contact) to hail.'; return
        if math.sqrt(sum(v*v for v in ship['object'])) > 1500: self.message = 'Close within 1,500 m to hail.'; return
        if ship.get('refused') or ship.get('hostile'): self.message = 'The crew will not talk to you'+(' after you fired on them.' if ship.get('hostile') else ' again.'); return
        # How much the stranded crew will really pay: more when their hull is failing.
        budget = ship.setdefault('budget',random.randint(70,200)+(60 if ship['hull'] < 20 else 0))
        self.hail = dict(budget=budget,counter=None,rounds=0)
        self.mode = 'hail'
        self.keys.clear()
        self.message = 'Channel open to the disabled ship.'

    def hail_ask(self, ask):
        h = self.hail
        if ask <= h['budget']: return self.hail_settle(ask)
        h['rounds'] += 1
        if h['rounds'] > 2:
            self.disabled_ship['refused'] = True
            self.hail = None
            self.mode = 'flight'
            self.message = 'Captain: "Pirate. We will wait for the station." Channel closed.'
            return
        h['counter'] = h['budget']//10*10
        self.message = f'Captain: "{ask} is robbery. We can pay {h["counter"]} credits." (4 accepts)'

    def hail_settle(self, fee):
        if self.p.fuel < 1: self.message = f'You need at least {litres(1)} of fuel to restart their drive.'; return
        self.p.fuel = round(self.p.fuel-1,5)
        self.p.earn(fee,'Drive restart','jobs')
        self.end_hail(f'Drive restarted with {litres(1)} of your fuel. The crew paid {fee} credits and jumped clear.')

    def hail_cargo(self):
        if self.p.fuel < 1: self.message = f'You need at least {litres(1)} of fuel to restart their drive.'; return
        space = self.p.capacity-sum(self.p.cargo)
        if space <= 0: self.message = 'Hold full: they cannot pay in cargo.'; return
        good = random.choice((0,1,3,4,5))
        tonnes = min(space,max(1,self.hail['budget']//max(1,quote(self.p.system,good,False))),6)
        self.p.fuel = round(self.p.fuel-1,5)
        self.p.add_cargo(good,tonnes)
        self.end_hail(f'Drive restarted. The crew paid in cargo: {crates(tonnes)} of {GOODS[good].lower()}.')

    def end_hail(self, message):
        self.explode(self.disabled_ship['object'],.4)
        self.disabled_ship = self.ship_target = self.hail = None
        self.assist_spawn_timer = self.distress_delay()
        self.mode = 'flight'
        self.message = message
        self.checkpoint()

    def draw_hail(self):
        d,h = self.d,self.hail
        d.text(35,85,'COMMS / DISABLED SHIP',GOLD)
        d.text(45,140,'Captain: "Our drive is dead.')
        d.text(45,168,f'Restart us? It takes {litres(1)} of your fuel. Your price?"')
        for i,ask in enumerate(HAIL_ASKS): d.text(45,230+i*36,f'{"ABC"[i]}  Ask {ask} credits')
        d.text(45,338,f'Y  Accept their offer of {h["counter"]} credits' if h['counter'] else 'Y  (no counter-offer yet)',GREEN if h['counter'] else (120,140,150))
        d.text(45,374,'P  Ask for cargo instead')
        d.text(45,440,f'Rejected: {h["rounds"]} of 2. Push too hard and they hang up.',(135,175,185))
        d.text(45,476,'Destroying it spills cargo; lawful space fines you.',(135,175,185))
        d.text(45,540,'BACKSPACE closes.',(135,175,185))

    def faults_spared(self):
        """Herbert's lessons: his first trips (while he is on call) and a licence lesson. Nothing on the ship goes wrong."""
        h = self.p.herbert
        return (h['stage'] != 'gone' and h['trips'] < herbert.ON_CALL_TRIPS) or self.p.licence['lesson'] is not None

    def guidance_down(self):
        """Why Y guidance is offline ('damage', 'wear' or 'flare'), or None when it works."""
        if self.faults_spared(): return None
        if 'guidance' in self.faults: return 'damage'
        if getattr(self,'guidance_worn',False): return 'wear'
        if solar_flare() > 0: return 'flare'
        return None

    def fault_labels(self):
        labels = {FAULT_LABELS[name] for name in self.faults}
        if self.guidance_down(): labels.add(FAULT_LABELS['guidance'])
        return sorted(labels)

    def handling(self):
        # A battered hull answers the controls slowly: 100% at full hull, 40% at zero.
        return .4+.6*max(0,min(100,self.p.hull))/100

    def update_faults(self, dt):
        self.fault_timer -= dt
        if self.fault_timer > 0: return
        self.fault_timer = 3.
        before = set(self.faults)
        self.faults = set() if self.faults_spared() else \
            {name for name,limit in DAMAGE_FAULTS.items() if self.p.hull < limit and random.random() < .2+.6*(limit-self.p.hull)/limit}
        new = self.faults-before
        if new: self.message = 'DAMAGE: '+', '.join(FAULT_LABELS[name] for name in sorted(new))+'. Station repairs fix it.'

    def disabled_ship_struck(self):
        # Like stations, a stranded crew allows for stray fire from a fight nearby before shooting back.
        ship,now = self.disabled_ship,time.time()
        if ship.get('hostile'):
            self.message = f'Disabled ship hit: hull {ship["hull"]/40*100:.0f}%.'
            return
        if now-ship.get('strike_at',0) > STRAY_SHOT_RESET: ship['strikes'] = 0
        ship['strikes'] = ship.get('strikes',0)+1
        ship['strike_at'] = now
        if ship['strikes'] > STRAY_SHOT_LIMIT:
            ship['hostile'] = True
            self.message = f'Disabled ship hit: hull {ship["hull"]/40*100:.0f}%. They turn to fight.'
            return
        left = STRAY_SHOT_LIMIT-ship['strikes']
        self.message = (f'RADIO, disabled ship: "Cease fire! You hit us, we are a stranded vessel." Hull {ship["hull"]/40*100:.0f}%. '
                        +(f'{left} more hit{"s" if left > 1 else ""} and they fire back.' if left else 'One more hit and they fire back.'))
        self.radio('DISABLED SHIP','urgency','Cease fire! You hit us, we are a stranded vessel.')
        self.alert = dict(text=self.message,remaining=5.,elapsed=0.)

    @staticmethod
    def new_heading(facing):
        """A new ship's facing and up: upright (camera -y, screen-up) made perpendicular. Plain lists, so
        turn_world can rotate them in place; they are directions, so move_world never touches them."""
        _,ey,ez = ships.basis(facing,(0.,-1.,0.))
        return list(ez),list(ey)

    @staticmethod
    def steer_facing(facing, up, step, dt):
        """A ship faces the way it moved this frame (`step` metres in `dt` s). Slower than STEER_MIN_SPEED it holds its
        heading: a speed, not a distance, so it is the same at any frame rate."""
        if dt <= 0 or not all(math.isfinite(v) for v in step): return
        if math.sqrt(sum(v*v for v in step)) <= STEER_MIN_SPEED*dt: return
        _,ey,ez = ships.basis(step,up)
        facing[:],up[:] = ez,ey

    def dress_enemy(self):
        """The new enemy's hull and heading: police fly the Harrier, pirates anything. It spawns facing the way you face."""
        self.enemy_model = ships.POLICE if self.enemy_kind == 'police' else ships.pirate_model()
        self.enemy_facing,self.enemy_up = self.new_heading((0.,0.,1.))

    def dress_disabled(self, ship):
        """A disabled ship's hull (never a police Harrier, fixed by its id so a resume shows the same hull) and a random
        horizontal heading; it never steers."""
        angle = random.uniform(0,2*math.pi)
        ship['model'] = ships.disabled_model(random.Random(str(ship.get('ident','')))) if ship.get('ident') else ships.disabled_model()
        ship['facing'],ship['up'] = self.new_heading((math.sin(angle),0.,math.cos(angle)))

    def distress_delay(self):
        """Seconds until a ship in this system calls for help; most flights have none."""
        return random.uniform(*DISTRESS_DELAY) if random.random() < DISTRESS_CHANCE else 1e9

    def spawn_distress(self):
        direction = [random.uniform(-1,1),random.uniform(-.3,.3),random.uniform(-1,1)]
        length = math.sqrt(sum(v*v for v in direction)) or 1
        reach = random.uniform(*DISTRESS_RANGE)
        nature = random.choice(list(DSC_NATURES))
        now = time.time()
        self.disabled_ship = dict(object=[v/length*reach for v in direction],hull=40,nature=nature,
            ident=f'{random.randint(200,799)} {random.randint(0,999):03d} {random.randint(0,999):03d}',
            sent=now,lost_at=now+random.uniform(*DSC_NATURES[nature]),next_alert=now,acknowledged=False,detected=False)
        self.dress_disabled(self.disabled_ship)
        self.assist_spawn_timer = 1e9

    def distress_bearing(self, obj):
        """Range (m) and bearing (degrees clockwise from your nose) to a contact."""
        x,_,z = obj[:3]
        return math.sqrt(sum(v*v for v in obj[:3])),round(math.degrees(math.atan2(x,z)))%360

    def update_distress(self):
        ship = self.disabled_ship
        if not ship or 'ident' not in ship: return
        now = time.time()
        reach,bearing = self.distress_bearing(ship['object'])
        if not ship['detected'] and reach <= self.effective_radar_range():
            ship['detected'] = True
            self.message = 'Disabled ship on scanner (gold). N hails within 1,500 m.'
        if now >= ship['lost_at'] and reach > 1500 and not ship.get('hostile'):
            self.disabled_ship = None
            if self.ship_target is ship['object']: self.ship_target = None
            if 'dsc' in self.p.equipment:
                self.message = f'DSC: {ship["ident"]} lost with all hands.'
                self.radio('DSC','safety')
            self.assist_spawn_timer = self.distress_delay()
            return
        if 'dsc' in self.p.equipment and not ship['acknowledged'] and now >= ship['next_alert']:
            ship['next_alert'] = now+DSC_REPEAT
            text = f'DSC DISTRESS ALERT  {ship["ident"]}  {ship["nature"].upper()}  {reach/1000:.1f} km, bearing {bearing:03d}.'
            self.message = text
            if not ship.get('logged'):   # the cockpit alert repeats; the log keeps the one call
                ship['logged'] = True
                self.radio('DSC','distress',f'MAYDAY {ship["ident"]}: {ship["nature"]}, {reach/1000:.1f} km, bearing {bearing:03d}.')
            self.alert = dict(text=text,remaining=5.,elapsed=0.)

    def acknowledge_distress(self):
        ship = self.disabled_ship
        if not ship or 'ident' not in ship: return
        ship['acknowledged'] = True
        self.ship_target = ship['object']
        base = self.session_mode()
        if base in ('flight','cruise'): self.mode,self.comms_number_typing = base,False   # back to the cockpit to fly there
        self.message = f'DSC: {ship["ident"]} acknowledged and tracked. N hails within 1,500 m.'
        self.licence_skill('dsc')

    def update_disabled_ship(self, dt):
        # A crew under attack swings what little thrust they have to aim back at you.
        ship = self.disabled_ship
        if not ship or not ship.get('hostile'): return
        if math.sqrt(sum(v*v for v in ship['object'])) > 1200: return
        ship['shot_timer'] = ship.get('shot_timer',1.5)-dt
        if ship['shot_timer'] > 0: return
        ship['shot_timer'] = 2.8
        self.enemy_shot = dict(position=ship['object'][:3],kind='disabled',remaining=.25)
        if random.random() < .3+.5*max(0,ship['hull'])/40:
            self.damage(5)
            self.message = 'The disabled ship is returning fire!'

    def explode(self, position, size=1.):
        self.explosions.append(dict(position=list(position[:3]),remaining=.8,size=size))

    def update_explosions_and_missiles(self, dt):
        for e in self.explosions: e['remaining'] -= dt
        self.explosions = [e for e in self.explosions if e['remaining'] > 0]
        for m in self.missiles_in_flight[:]:
            if self.enemy is None:
                self.missiles_in_flight.remove(m)
                self.explode(m['position'],.3)
                continue
            delta = [t-p for t,p in zip(self.enemy[:3],m['position'])]
            distance = math.sqrt(sum(v*v for v in delta))
            if distance <= MISSILE_SPEED*dt+60:
                self.missiles_in_flight.remove(m)
                self.destroy_enemy()
                continue
            for i in range(3): m['position'][i] += delta[i]/distance*MISSILE_SPEED*dt

    def target_status(self):
        """Name, shield % and hull % of the ship under attack, for the cockpit readout."""
        if self.enemy is not None and (self.ship_target is None or self.ship_target is self.enemy):
            full = ENEMY_STRENGTH.get(self.enemy_kind,6)
            half = full/2
            strength = max(0,min(full,self.enemy[3]))
            return self.enemy_kind.upper(),max(0,strength-half)/half*100,min(strength,half)/half*100
        if self.disabled_ship and self.ship_target is self.disabled_ship['object']:
            return 'DISABLED SHIP',0.,max(0,self.disabled_ship['hull'])/40*100
        return None

    def spill_cargo(self, position, goods):
        """A destroyed ship leaves cargo canisters that fitted scoops can collect."""
        self.fragments += [[position[0]+random.uniform(-40,40),position[1]+random.uniform(-25,25),position[2],good,'canister'] for good in goods]

    def destroy_enemy(self):
        if self.enemy is not None:
            self.explode(self.enemy)
            # Pirates carry plunder; police holds hold seized contraband.
            loot = (0,1,3,4,5,6,7,8,9) if self.enemy_kind == 'pirate' else (6,7)
            spilled = random.randint(1,3) if self.enemy_kind == 'pirate' else random.randint(0,2)
            self.spill_cargo(self.enemy,[random.choice(loot) for _ in range(spilled)])
        else: spilled = 0
        self.enemy = self.enemy_model = self.enemy_facing = self.enemy_up = None
        self.ship_target = None
        if self.enemy_kind == 'police':
            self.p.fine += 150
            self.minor_offence = None
            if self.enemy_police_system is not None:
                system = self.enemy_police_system
                self.station_hostilities[system] = True
                self.station_hostile_until[system] = time.time()+HOSTILITY_COOLDOWN_SECONDS
                self.p.station_police_defeated[system] = min(STATION_POLICE_CAPACITY,self.p.station_police_defeated[system]+1)
            self.enemy_police_system = None
        else: self.p.earn(35,'Pirate bounty','bounty')
        self.p.kills += 1
        self.spawn = 24
        self.message = ('Police ship destroyed. Fine +150 cr.' if self.enemy_kind == 'police' else 'Hostile destroyed. Bounty: 35 credits.')+(' Cargo canisters spilled: fly slowly to scoop.' if spilled else '')
        if self.enemy_kind != 'police': self.licence_skill('combat')   # after the message, so the logbook line joins it
        self.checkpoint()

    def station_job_board(self):
        board = self.p.job_boards[self.p.system]
        now = time.time()
        if not board['refresh_at']:
            board.update(refresh_at=now+86400,used=[0,0,0])
        elif now >= board['refresh_at']:
            periods = int((now-board['refresh_at'])//86400)+1
            board.update(refresh_at=board['refresh_at']+periods*86400,used=[0,0,0])
        rng = random.Random(f"{self.p.system}:{board['refresh_at']}")
        limits = [rng.randint(2,3),rng.randint(1,2),1]
        titles = [rng.choice(['Food loading','Medical cargo loading','Machinery loading']),
                  rng.choice(['Supply manifest audit','Warehouse stocktake','Inbound freight audit']),
                  rng.choice(['Power-panel service','Airlock service','Coolant-system service'])]
        return board,limits,titles

    def start_job(self, kind):
        if self.mode != 'jobs' or self.p.dock_job is not None: return
        board,limits,titles = self.station_job_board()
        if board['used'][kind] >= limits[kind]:
            self.message = 'No shifts left. Pick another, or wait for the refresh.'
            return
        board['used'][kind] += 1
        seed = f"{self.p.system}:{board['refresh_at']}:{kind}:{board['used'][kind]}"
        self.p.dock_job = dict(seed=seed,title=titles[kind],kind=kind,step=0,correct=0,elapsed=0.,answer=0,prompt='',choices=['','',''])
        self.job_question()
        self.message = 'Shift started.'
        self.checkpoint()

    def job_question(self):
        j = self.p.dock_job
        rng = random.Random(str(j.get('seed','legacy'))+':'+str(j['step']))
        if j['kind'] == 0:
            labels = rng.sample(['FOOD','MEDICINE','MACHINERY','TEXTILES','COMPUTERS','ORE'],3)
            label = rng.choice(labels)
            choices = [name+' bay' for name in labels]
            prompt,answer = 'Crate label: '+label+'. Select its loading bay.',choices.index(label+' bay')
        elif j['kind'] == 1:
            expected = rng.randint(12,60)
            actual = expected+rng.choice([-5,-3,-2,0,2,3,5])
            prompt = f'Manifest: {expected} crates. Counted: {actual}. Report the stock.'
            discrepancy = abs(actual-expected) or rng.randint(1,5)
            choices = ['Short by '+str(discrepancy),'Matches manifest','Surplus of '+str(discrepancy)]
            answer = 0 if actual < expected else 2 if actual > expected else 1
        else:
            tasks = [('Before opening a live panel?', ['Isolate power','Remove cover','Touch wiring'],0),
                     ('Power isolated. Before replacing a part?', ['Restart power','Verify zero voltage','Skip checks'],1),
                     ('New part installed. Before restoring power?', ['Leave tools inside','Remove safety labels','Secure covers and clear tools'],2),
                     ('Covers secured. Next step?', ['Run diagnostic test','Open fuel valve','Discard service log'],0),
                     ('Diagnostic passed. Finish with?', ['Bypass safeguards','Record the repair','Remove covers'],1)]
            tasks += [('A coolant leak is reported. First action?', ['Isolate the affected circuit','Increase pressure','Ignore the alarm'],0),
                      ('Airlock seal inspection finds a crack. What next?', ['Approve departure','Replace the seal','Disable the indicator'],1),
                      ('A replacement part has the wrong rating. What next?', ['Force it to fit','Remove its label','Request the correct part'],2)]
            tasks += [
                ('Battery casing is swollen. What should you do?', ['Disconnect and quarantine it','Recharge it harder','Flatten the casing'],0),
                ('A fuse keeps blowing. Next action?', ['Fit a larger fuse','Find the underlying fault','Bridge the contacts'],1),
                ('A pump runs dry. What should you do first?', ['Increase pump speed','Silence the alarm','Stop the pump and inspect supply'],2),
                ('A cable has damaged insulation. Best action?', ['Replace the damaged cable','Wrap it in paper','Leave it exposed'],0),
                ('A bearing overheats on the test stand. Next action?', ['Ignore the temperature','Stop and inspect lubrication','Increase the load'],1),
                ('A panel smells burnt. First action?', ['Open it while powered','Spray coolant inside','Isolate power and report it'],2),
                ('Pressure rises beyond the safe limit. What next?', ['Stop and isolate the pressure source','Override the limit','Increase supply'],0),
                ('A tool is missing after a repair. What next?', ['Launch immediately','Account for tools before energising','Close the service log'],1),
                ('A sensor gives inconsistent readings. Best check?', ['Tape over the display','Declare it normal','Compare with a calibrated reference'],2),
                ('A connector is corroded. What should you do?', ['Replace or service it to specification','Force it together','Paint over the corrosion'],0),
                ('A seal fails its leak test. What next?', ['Approve it anyway','Replace and retest the seal','Raise operating pressure'],1),
                ('A replacement motor spins backwards. What next?', ['Run it at full speed','Remove the guards','Isolate and check the wiring'],2),
                ('A load exceeds the hoist rating. Best action?', ['Use correctly rated lifting gear','Lift it quickly','Disable the load sensor'],0),
                ('A service hatch will not latch. What next?', ['Hold it with a loose tool','Repair the latch before release','Ignore it in vacuum'],1),
                ('A diagnostic reports a ground fault. What next?', ['Bypass the ground','Clear the fault log','Isolate and trace the fault'],2),
                ('A fire alarm sounds during service. First action?', ['Stop work and follow evacuation procedure','Finish the shift first','Mute all alarms'],0),
                ('Two containers have unreadable labels. Best action?', ['Guess their contents','Quarantine and identify them','Mix them together'],1),
                ('A torque setting is unknown. What next?', ['Tighten as hard as possible','Use the last tool setting','Check the service specification'],2),
                ('A fuel coupling leaks during testing. First action?', ['Stop and isolate the fuel supply','Keep testing','Add more fuel'],0),
                ('A safety interlock fails. What next?', ['Bypass it permanently','Replace and verify it','Hide the fault'],1),
                ('A repaired unit passes only once in five tests. What next?', ['Mark it reliable','Skip further tests','Find the intermittent fault'],2),
                ('A maintenance record has no part serial number. What next?', ['Record the verified serial number','Invent a number','Leave the record blank'],0)]
            order = random.Random(str(j.get('seed','legacy'))).sample(range(len(tasks)),5)
            prompt,choices,answer = tasks[order[j['step']]]
        correct = choices[answer]
        rng.shuffle(choices)
        j.update(prompt=prompt,choices=choices,answer=choices.index(correct))

    def answer_job(self, choice):
        j = self.p.dock_job
        if self.mode != 'jobs' or j is None or j['step'] >= 5: return
        correct = choice == j['answer']
        j['correct'] += int(correct)
        j['step'] += 1
        self.message = 'Correct. Task recorded.' if correct else 'Wrong. Base pay safe; bonus reduced.'
        if j['step'] < 5: self.job_question()
        self.checkpoint()

    def update_job(self, dt):
        j = self.p.dock_job
        if self.mode != 'jobs' or j is None: return
        duration = (60,75,90)[j['kind']]
        j['elapsed'] = min(duration,j['elapsed']+dt)
        if j['elapsed'] < duration or j['step'] < 5: return
        base,bonus = ((15,2),(20,3),(25,3))[j['kind']]
        pay = base+bonus*j['correct']
        self.p.earn(pay,'Station job','jobs')
        if j['kind'] == 2: self.p.workshop_xp += 10
        self.p.dock_job = None
        self.message = f'Shift complete: {pay} cr paid.'+(' Workshop experience +10.' if j['kind'] == 2 else '')
        self.checkpoint()

    def draw_jobs(self):
        d,j = self.d,self.p.dock_job
        d.text(35,85,'STATION JOBS',GOLD)
        if j is None:
            board,limits,titles = self.station_job_board()
            hours,minutes = divmod(max(0,math.ceil((board['refresh_at']-time.time())/60)),60)
            d.text(45,115,f'Refresh in {hours}h {minutes:02}m.')
            for i in range(3):
                remaining = limits[i]-board['used'][i]
                pay = ('15-25','20-35','25-40')[i]
                line = f'{titles[i]} / {remaining} left / {pay} cr'

                d.rect(35,150+i*75,BOX_W-10,60,GOLD if i == self.job_selected else (45,105,115))
                d.text(45,170+i*75,('> ' if i == self.job_selected else '  ')+line,GOLD if i == self.job_selected else GREEN)
            d.text(45,440,'No fuel or kit needed.')
            d.text(45,480,'Workshop: 10 XP a shift, up to +5% repair chance.')
            d.text(45,520,'Click a job, A/B/C, or arrows and ENTER.')
        else:
            duration = (60,75,90)[j['kind']]
            d.text(45,155,j.get('title',['CARGO HANDLING','INVENTORY CHECKS','WORKSHOP ASSISTANT'][j['kind']]),GOLD)
            d.text(45,205,f'Tasks {j["step"]}/5   Correct {j["correct"]}   Shift time remaining {math.ceil(duration-j["elapsed"])}s')
            if j['step'] < 5:
                d.text(45,280,j['prompt'],GOLD)
                for i,choice in enumerate(j['choices']): d.text(60,350+i*55,f'{"ABC"[i]}. {choice}')
            else: d.text(45,290,'Tasks done. Pay follows when the shift ends.')
            d.text(45,555,'Leaving pauses the shift.')
        d.text(45,610,f'Workshop XP: {self.p.workshop_xp}. BACKSPACE: Money.')

    def exchange_available(self):
        return not self.p.deep_space

    def exchange_terms(self):
        """(fee % Crymto -> credits, fee % credits -> Crymto, chance of a compliance check) at this port."""
        launder, buy, check = EXCHANGE_TERMS.get(PROFILES[self.p.system][0],(40,10,.5))
        return launder, buy, check*self.customs_chance(self.p.system)

    def convert_crymto(self, launder=True):
        if self.mode != 'exchange' or not self.exchange_available(): return
        balance = self.p.crymto if launder else self.p.credits
        amount = math.floor(balance if self.exchange_amount is None else min(balance,self.exchange_amount))
        launder_fee,buy_fee,check = self.exchange_terms()
        received = amount*(100-(launder_fee if launder else buy_fee))//100
        if received < 1:
            self.message = 'Too small after the fee. Nothing taken.'
            return
        if launder and check and random.random() < check:
            # A lawful port's compliance check: part of the Crymto is frozen and the rest is refused; a fine follows.
            seized,fine = amount*COMPLIANCE_SEIZE//100, amount*COMPLIANCE_FINE//100
            self.p.crymto -= seized
            self.p.fine += fine
            self.p.book('fines',-seized)
            self.p.log_money('out','Crymto frozen',seized,'CYM')
            self.message = f'COMPLIANCE CHECK: {seized} Crymto frozen, {fine} cr fine. Nothing exchanged.'
            self.checkpoint()
            return
        if launder:
            self.p.crymto -= amount
            self.p.log_money('out','Exchange',amount,'CYM')
            self.p.credits += received
            self.p.log_money('in','Exchange',received)
        else:
            self.p.credits -= amount
            self.p.log_money('out','Exchange',amount)
            self.p.crymto += received
            self.p.log_money('in','Exchange',received,'CYM')
        self.message = f'Exchanged {amount} '+('Crymto' if launder else 'credits')+f' for {received} '+('credits' if launder else 'Crymto')+'. Fee included.'
        self.checkpoint()

    def draw_exchange(self):
        d = self.d
        d.text(35,85,'CRYMTO EXCHANGE / '+SYSTEMS[self.p.system][0].upper(),GOLD)
        d.text(45,145,f'Credits: {self.p.credits:.2f}    Crymto: {self.p.crymto}')
        launder_fee,buy_fee,check = self.exchange_terms()
        government = PROFILES[self.p.system][0]
        d.text(45,205,'Contraband pays Crymto. Crymto survives ship loss.')
        if self.p.crymto_accepted: d.text(45,240,f'{government} port: Crymto pays for anything, before credits.',(120,220,140))
        else: d.text(45,240,'Contraband: Crymto first. Lawless and Wartorn ports take it for anything.')
        d.text(45,290,f'Crymto to credits: {launder_fee}% fee. Credits to Crymto: {buy_fee}% fee.',GOLD)
        if check: d.text(45,320,f'{government} compliance: {check*100:.0f}% chance of a check; it freezes {COMPLIANCE_SEIZE}% and fines {COMPLIANCE_FINE}%.',RED)
        else: d.text(45,320,'No compliance checks at this port.',(120,220,140))
        d.text(45,355,'Rounded down to whole units.')
        for i,launder in enumerate((True,False)):
            balance = self.p.crymto if launder else self.p.credits
            amount = math.floor(balance if self.exchange_amount is None else min(balance,self.exchange_amount))
            net = amount*(100-(launder_fee if launder else buy_fee))//100
            d.text(45,425+i*45,f'{amount} '+('Crymto -> ' if launder else 'credits -> ')+str(net)+(' credits' if launder else ' Crymto'))
        d.text(45,550,'Pick an amount, then a conversion. BACKSPACE: Money.')

    def active_text_field(self):
        if self.comms_typing_now(): return self,'comms_line',comms_max_text()
        if self.mode == 'comms' and self.comms_number_typing: return self,'comms_number_text',7
        if self.mode == 'redeem': return (self,'pay_amount_text',6) if self.pay_field == 'amount' else (self,'credit_code_text',40)
        if self.mode == 'notes': return self.p,'notes',4000
        if self.mode == 'rename' or (self.mode == 'intro' and self.intro_page == 0 and not self.intro_online()): return self.p,'name',24
        if self.mode == 'choose_name': return self,'choose_name_text',names.MAX_LEN+4
        if self.mode == 'registry': return self,'registry_text',names.MAX_LEN+4
        if self.mode == 'feedback': return self,'feedback_text',1500
        if self.mode == 'bank' and self.bank_custom is not None: return self,'bank_custom',9
        return None

    def text_input(self, text):
        if self.inbox_blocks_input(): return
        swallow,self.swallow_text = getattr(self,'swallow_text',None),None
        if swallow and text.lower() == swallow: return
        field = self.active_text_field()
        if field is None: return
        owner,name,limit = field
        before = '' if self.text_selection_all and self.text_selection_mode == self.mode else getattr(owner,name)
        self.text_selection_all = False
        text = text.replace('\r\n','\n').replace('\r','\n')
        text = ''.join(c for c in text if c.isprintable() or c == '\n' and self.mode not in ('redeem','rename','choose_name','registry','intro') and name != 'comms_line')
        if name in ('bank_custom','pay_amount_text'): text = ''.join(c for c in text if c.isdigit())
        if name == 'comms_number_text': text = ''.join(c for c in text if c.isdigit() or c in 'RDrd-').upper()
        setattr(owner,name,(before+text)[:limit])
        if self.mode == 'notes': self.notes_scroll = 0

    def handle_clipboard(self, action):
        field = self.active_text_field()
        if field is None: return
        owner,name,_ = field
        if action == 'select_all':
            self.text_selection_all = True
            self.text_selection_mode = self.mode
            return
        try:
            if action == 'paste':
                text = self.d.clipboard_text()
                if not text: self.message = 'Clipboard has no text.'; return
                self.text_input(text.strip() if self.mode in ('redeem','rename','choose_name','registry') else text)
            elif action in ('copy','cut'):
                self.d.set_clipboard(getattr(owner,name))
                if action == 'cut': setattr(owner,name,''); self.text_selection_all = False
                self.message = 'Text copied to clipboard.'
        except (OSError,RuntimeError) as error:
            self.message = 'Clipboard unavailable: '+str(error)

    def feedback_entry(self):
        return dict(id=uuid.uuid4().hex,kind=self.feedback_type,text=self.feedback_text.strip(),created=time.time(),
                    version=VERSION,platform=sys.platform,screen=self.feedback_return,
                    system='Deep space' if self.p.deep_space else SYSTEMS[self.p.system][0])

    def save_feedback(self):
        if not self.feedback_text.strip():
            self.feedback_error = 'Write a description first.'
            return False
        self.feedback_error = None
        try:
            entry = self.feedback_entry()
            FEEDBACK_OUTBOX.mkdir(parents=True,exist_ok=True)
            path = FEEDBACK_OUTBOX/(entry['id']+'.json')
            temp = path.with_suffix('.tmp')
            temp.write_text(json.dumps(entry),encoding='utf-8')
            temp.replace(path)
            self.feedback_path = str(path)
            self.feedback_text = ''
            label = 'Bug report' if entry['kind'] == 'bug' else 'Suggestion'
            self.message = f'{label} logged; sent the next time this computer is online.'
            if getattr(self,'checkin',None) is not None:
                try: self.checkin.nudge()   # sends it now, not at the next half-hourly check-in
                except AttributeError: pass
            return True
        except OSError as error:
            self.feedback_error = 'Could not log feedback: '+str(error)
            return False

    def feedback_waiting(self):
        try: return sum(1 for _ in FEEDBACK_OUTBOX.glob('*.json'))
        except OSError: return 0

    def draw_feedback(self):
        d = self.d
        d.text(35,85,'ALPHA TEST REPORT',GOLD)
        d.text(35,125,'What happened, how, and what you expected.')
        d.rect(35,205,BOX_W,305,GREEN)
        lines = []
        for paragraph in self.feedback_text.split('\n'):
            lines.extend(textwrap.wrap(paragraph,89) or [''])
        shown = lines[-11:]
        for i,line in enumerate(shown):
            if i == len(shown)-1: self.text_cursor(45,215+i*25,line,(160,225,213))
            else: d.text(45,215+i*25,line)
        d.text(45,490,f'{len(self.feedback_text)}/1500 characters',GOLD)
        d.text(35,535,'Sent when this computer is next online.')
        d.text(35,570,'Includes version, platform, screen and system. No save file.')
        error = getattr(self,'feedback_error',None)
        if error and not self.feedback_text.strip(): d.text(300,490,error,RED)
        waiting = self.feedback_waiting()
        if waiting: d.text(35,610,f'{waiting} report{"s" if waiting > 1 else ""} waiting to send.',GOLD)

    INTRO = [
        ('WELCOME, SKIPPER',[
            f'A small ship and {START_CREDITS} credits.',
            'Your name?']),
        ('MAKE YOUR NAME',[
            'Eight star systems. Buy low, sell high.',
            'Trade, smuggle or hunt pirates. Break the law and police come.']),
        ('WHO RUNS THE GALAXY',[
            'The Sovereign Trade Assembly (STA) makes the rules.',
            'Online, some ships are real pilots.']),
        ('YOU ARE NOT ALONE',[
            'Herbert, an old hauler, will show you the ropes.',
            'Press 2 on your keyboard for the VMS (Vessel Management System), your ship\'s computer.',
            'Alpha test. Bugs or ideas: Ctrl+0, anywhere.'])]

    def intro_online(self):
        """Online the STA registry holds the name, so the opening pages don't ask for one."""
        return getattr(self,'remote_save',None) is not None

    def intro_next(self):
        if self.intro_page == 0 and not self.intro_online():
            self.p.name = self.p.name.strip()
            if not self.p.name and not self.intro_name_skipped:
                self.intro_name_skipped = True
                self.message = 'Type a skipper name, or ENTER again to stay Unnamed.'
                return
        if self.intro_page < len(self.INTRO)-1:
            self.intro_page += 1
            return
        self.finish_intro()

    def finish_intro(self):
        """The opening pages are done with, by Start flying or by Back: Herbert's call can come."""
        self.p.name = self.p.name.strip()
        self.p.intro_seen = True
        self.tutor.intro_closed()
        self.mode = self.intro_return
        self.message = 'Welcome aboard, Skipper. Ctrl+0: feedback.'
        self.checkpoint()

    def draw_intro(self):
        d = self.d
        title,paragraphs = self.INTRO[self.intro_page]
        d.text(35,85,title,GOLD)
        d.text(900,85,f'{self.intro_page+1} / {len(self.INTRO)}',GOLD)
        y = 140
        for paragraph in paragraphs:
            for line in textwrap.wrap(paragraph,88):
                d.text(45,y,line)
                y += 26
            y += 16
        if self.intro_page == 0 and not self.intro_online():
            d.text(45,y,'SKIPPER NAME',GOLD)
            d.rect(45,y+28,620,46,GOLD)
            if self.text_selection_all and self.text_selection_mode == 'intro' and self.p.name: d.fill(50,y+34,len(self.p.name)*11+8,34,(20,65,70))
            self.text_cursor(57,y+40,self.p.name)
            d.text(45,y+90,'Change it later: Menu, Skipper name.',(135,175,185))
        d.text(45,615,'ENTER continues.',(135,175,185))

    def finish_rename(self):
        self.p.name = self.p.name.strip()
        self.mode = self.rename_return
        self.message = f'Skipper name set: {self.p.name or "Unnamed"}.'
        self.checkpoint()

    PAY_OFFLINE = 'Payment codes work online, docked at a station.'
    MONEY_ACTIONS = (('Bank / storage  B',ord('1')),('Crymto exchange  X',ord('2')),('Payment codes  R',ord('3')),('Pay fines  F',ord('4')))

    def payments_online(self):
        """The save server can be asked: connected, reachable at the last upload, not in conflict."""
        remote = getattr(self,'remote_save',None)
        return remote is not None and not getattr(remote,'conflicted',False) and getattr(remote,'last_upload_ok',None) is not False

    def payments_available(self):
        """Payment codes need the save server and a station to be docked at."""
        return self.payments_online() and self.session_mode() == 'market' and not self.p.deep_space

    def set_pay_request(self, value):
        """The create waiting for a clear answer, dict(amount, request_id) or None, kept in sync.json too so a
        restart can still ask for its code (the code itself is never stored)."""
        self.pay_request = value
        self.pay_recoveries = 0
        self._saved_payment_checked = True   # this session's own request: the startup recovery is not for it
        remote = getattr(self,'remote_save',None)
        if remote is not None: remote.set_pending_payment(None if value is None else dict(value))

    def resume_payment(self):
        """Recover, with the same request id, a create without a clear answer: the server returns the code if that
        request made one (before its docking and opening checks, never charging twice) and otherwise makes nothing
        ('recover'). Only a Create press makes a new code. True if a call was started."""
        request = self.pay_request
        if request is None or self.inbox_busy() or not self.payments_online(): return False
        if self.pay_recoveries >= 5: return False   # enough for one session; Create (or the next start) asks again
        self.pay_recoveries += 1
        self.start_pay_job('pay_create','/v1/pay/create',dict(amount=request['amount'],request_id=request['request_id'],recover=True),retried=True)
        return True

    PAY_DEAD = dict(void='was cancelled and refunded',refunded='expired and was refunded',redeemed='was already redeemed')
    PAY_SETTLE_SECONDS = 60   # after this long since it was sent, a create the server has no record of was never made

    def recheck_payment(self):
        """Every frame: the one further recover a too-early 'No payment to recover' asked for, once the create is
        PAY_SETTLE_SECONDS old. Waits (and is also tried on the next start) while it can't be sent."""
        request = self.pay_request
        if not getattr(self,'pay_recheck',False): return
        if request is None: self.pay_recheck = False; return
        if time.time()-request.get('at',0) < self.PAY_SETTLE_SECONDS: return
        if self.resume_payment(): self.pay_recheck = False

    def resume_saved_payment(self):
        """Every frame until done: a create the last session left without a clear answer (sync.json) is asked
        again once, so its code is shown."""
        if getattr(self,'_saved_payment_checked',False): return
        remote = getattr(self,'remote_save',None)
        if remote is None or self.inbox_busy() or self.mode == 'intro': return
        pending = getattr(remote,'pending_payment',None)
        if pending is not None and self.pay_request is None: self.pay_request = dict(pending)
        if pending is None or self.resume_payment(): self._saved_payment_checked = True

    def submit_payment_field(self):
        """ENTER on the Payment codes screen: create from the amount box, or redeem the code box."""
        if self.pay_field == 'amount': self.create_payment_code(int(self.pay_amount_text) if self.pay_amount_text.isdigit() else 0)
        else: self.redeem_payment_code(self.credit_code_text)

    def create_payment_code(self, amount):
        """Ask the server for a code worth `amount` cr (it charges amount plus the fee), on a worker thread.
        One request id per attempt: until the server answers it clearly, Create sends that same request again
        (whatever amount is typed), so a lost reply is never charged twice and its code is still shown."""
        if self.inbox_blocks_input(): return
        request = self.pay_request
        if request is None and (type(amount) is not int or not payments.MIN_AMOUNT <= amount <= payments.MAX_AMOUNT):
            self.message = f'A payment code is for {payments.MIN_AMOUNT:,} to {payments.MAX_AMOUNT:,} cr.'
            return
        if not self.payments_available():
            self.message = self.PAY_OFFLINE
            return
        if request is None:
            fee = payments.fee(amount)
            if self.p.credits < amount+fee:
                self.message = f'Not enough credits: {amount:,} cr plus a {fee:,} cr fee.'
                return
            request = dict(amount=amount,request_id=secrets.token_hex(16),at=time.time())
            self.set_pay_request(request)
        elif amount != request['amount'] and self.message != self.pay_first_text(request):
            self.message = self.pay_first_text(request)   # say so first; Create again sends it
            return
        self.start_pay_job('pay_create','/v1/pay/create',dict(amount=request['amount'],request_id=request['request_id']))

    @staticmethod
    def pay_first_text(request):
        return f"Finishing your earlier {request['amount']:,} cr payment first. Create again sends it."

    def redeem_payment_code(self, text):
        """Redeem the code in `text` (any case, spaces or a missing dash are fine) on a worker thread."""
        if self.inbox_blocks_input(): return
        code = payments.normalise(text)
        if code is None:
            self.message = 'Code not recognised. No funds changed.'
            return
        if not self.payments_available():
            self.message = self.PAY_OFFLINE
            return
        self.start_pay_job('pay_redeem','/v1/pay/redeem',dict(code=code))

    def start_pay_job(self, kind, endpoint, body, retried=False):
        """A payment call by the inbox machinery: the save goes up first, uploads stay held until poll_inbox has
        mirrored the reply, and docked input waits ('Contacting station…')."""
        remote = self.remote_save
        self.checkpoint()
        self.start_inbox_job(kind,lambda: remote.call(endpoint,body,hold=True))
        self.inbox_job.update(before=self.message,endpoint=endpoint,body=body,retried=retried,started=time.time())
        self.message = self.CONTACTING

    def copy_payment_code(self, code):
        try:
            self.d.set_clipboard(code)
            return True
        except (AttributeError,OSError,RuntimeError): return False

    def payment_failed(self, job, error):
        """A payment call with no reply to mirror (call() has already released uploads)."""
        from save_sync import Conflict, Refused
        create = job['kind'] == 'pay_create'
        if isinstance(error,Refused):
            self.message = error.message
            # A 403 or 404 comes after the server has checked for a code made under this request id, and a 400 means
            # none can exist under it (malformed or mismatched): a clear no, so the next attempt is new. Anything
            # else (429, 401, 413, 426...) may be answered before that check, so the same request is kept.
            if create and error.status in (400,403,404):
                amount = job['body']['amount']
                if job['body'].get('recover') and error.status == 404:
                    request = self.pay_request
                    if request is not None and time.time()-request.get('at',0) < self.PAY_SETTLE_SECONDS:
                        # The first create may still be running on the server (its reply timed out, not its work):
                        # not conclusive yet. Ask once more when it is old enough (recheck_payment, every frame).
                        self.pay_recheck = True
                        # Should it still commit, the next upload conflict must take the charged server copy.
                        self.remote_save.mark_settle_unknown()
                        self.message = f'Checking your {amount:,} cr payment; if it went through, the code appears soon.'
                        return
                    self.message = f"Earlier {amount:,} cr payment never made; nothing charged."
                self.set_pay_request(None)
            return
        if isinstance(error,Conflict):
            # The server's save had moved on: take it, then ask once more against it (a create keeps its id).
            self.surface_rolled_back(resume=False)
            if not job['retried'] and self.payments_online():
                self.start_pay_job(job['kind'],job['endpoint'],job['body'],retried=True)
                return
            self.message = "Records changed. Try again." + (" No double charge." if create else '')
            return
        # No clear answer. If the server had settled, call() has fetched its save: adopt it now.
        adopted = self.surface_rolled_back(resume=False)
        if create:
            # It may have landed (whoever adopted the settled save): recover its code, which makes nothing new.
            # A save just adopted (the server's moved on) is worth another recover even after one.
            if (not job['retried'] or adopted) and self.resume_payment(): return
            self.message = "No answer from the station. Create again to retry; no double charge."
            return
        if adopted:
            for entry in reversed(self.p.trade_log[-5:]):
                if entry.get('side') == 'in' and str(entry.get('what','')).startswith('Pay from') and entry.get('time',0) >= job['started']-120:
                    self.message = f"Payment received: {entry['price']:,} cr ({entry['what']})."
                    return
        self.message = 'No answer from the station. If the code paid, your credits show it; else try again.'

    def mirror_payment(self, job):
        """Apply a payment reply exactly as the server settled it (apply_settlement, self-checked), show the
        code or the payment, then save and let uploads go. A reply that can't be mirrored takes the server copy."""
        reply,remote = job['reply'],self.remote_save
        create = job['kind'] == 'pay_create'
        dead,copied = None,False
        try:
            if type(reply) is not dict: raise TypeError('reply')
            if create:
                code,amount,fee,status = reply['code'],reply['amount'],reply['fee'],reply.get('status','live')
                if type(code) is not str or payments.normalise(code) != code or type(amount) is not int or type(fee) is not int: raise ValueError('code')
                # Paid for (now or by the lost first reply): show it whatever happens next.
                self.set_pay_request(None)
                self.pay_recheck = False
                dead = self.PAY_DEAD.get(status) if status != 'live' else None
                if status != 'live' and dead is None: dead = 'is no longer valid'
                if dead is None:
                    self.last_payment_code = code
                    copied = self.copy_payment_code(code)
                ledger = 'Payment code'
            else:
                sender,amount = reply['sender'],reply['amount']
                if type(sender) is not str or not sender.strip() or type(amount) is not int: raise ValueError('sender')
                ledger = f'Pay from {sender}'
            at = reply.get('at')
            if at is not None and (type(at) not in (int,float) or at != at): raise ValueError('at')
            # The server's time, so the statement line matches the server's copy.
            if apply_settlement(self.p,reply['applied'],ledger,at) != reply['applied']: raise ValueError('diverged')
        except (KeyError,TypeError,ValueError):
            self.start_inbox_job('resync',remote.resync)
            return
        clip = ' Copied to clipboard.' if create and copied else ' Use Copy code to copy it.' if create else ''
        if not create:
            self.message = f'Payment from {sender[:32]}: {amount:,} cr added.'
            self.credit_code_text = ''
        elif dead:   # a code that can't be used any more is shown, not copied
            self.message = f'Payment code {code} {dead}.'
        else:   # a replay (charged with the reply that was lost) reads the same
            self.message = f'Payment code {code} created: {amount:,} cr + {fee:,} cr fee.'+clip
            self.pay_amount_text = ''
        self.checkpoint()   # the mirrored save is offered while uploads are still held...
        remote.release()    # ...so the first upload after the payment carries it

    def pay_fines(self):
        if self.p.funds() < self.p.fine:
            self.message = f'Not enough credits. Fines: {self.p.fine} cr.'
        else:
            amount = self.p.fine
            self.p.spend(amount,'Fines')
            self.p.book('fines',-amount)
            self.p.fine = 0
            self.message = f'Paid {amount} cr in fines. Station hostility is separate.'
            self.checkpoint()

    def draw_money(self):
        d,p = self.d,self.p
        d.text(35,85,'MONEY',GOLD)
        for i,line in enumerate([f'Wallet: {p.credits:,.2f} credits',f'Crymto account: {p.crymto:,} CYM',
                                 f'Bank: {p.bank_balance:,.2f} credits',f'Outstanding fines: {p.fine:,} credits']):
            d.text(45,155+i*45,line)
        d.text(45,350,'Bank, exchange, payment codes, fines, jobs.')
        launder_fee = self.exchange_terms()[0] if self.exchange_available() else None
        d.text(45,435,'Crymto exchange: '+(f'{launder_fee}% fee to cash Crymto here' if launder_fee is not None else 'dock to exchange'))
        if self.money_return != 'market': d.text(45,480,'T Statement and E Reports work anywhere.')

        d.text(45,320,f'Pay fines: {p.fine:,} credits.')
        d.text(45,570,'Crymto, bank and stored cargo survive ship loss.')
        d.text(45,610,'BACKSPACE back. Dock for money services.' if self.money_return != 'market' else 'BACKSPACE: market.')

    def draw_payment_codes(self):
        d = self.d
        dim = (60,95,105)
        d.text(35,85,'MONEY / PAYMENT CODES',GOLD)
        if self.payments_available():
            d.text(45,125,'Pay a pilot: create a code and give it to them. Each pays once.',(135,175,185))
        else:
            d.text(45,125,self.PAY_OFFLINE,RED)
        for field,top,heading,text in (('code',160,'REDEEM A CODE','Paste a code like FH-ABCD-EFGH, then ENTER.'),
                                       ('amount',380,'CREATE A CODE',f'Credits, {payments.MIN_AMOUNT:,} to {payments.MAX_AMOUNT:,}, then ENTER.')):
            focused = self.pay_field == field
            d.text(45,top,heading,GREEN if focused else dim)
            d.text(45,top+30,text)
            value = self.credit_code_text if field == 'code' else self.pay_amount_text
            box = top+85
            d.rect(35,box,BOX_W,60,GREEN if focused else dim)
            if focused and self.text_selection_all and self.text_selection_mode == 'redeem': d.fill(40,box+5,max(20,len(value)*11+20),42,(20,65,70))
            if focused: self.text_cursor(45,box+20,value)
            else: d.text(45,box+20,value,dim)
        amount = int(self.pay_amount_text) if self.pay_amount_text.isdigit() else 0
        if self.pay_request:
            line = f"No answer yet on the {self.pay_request['amount']:,} cr code: Create code asks again."
        elif payments.MIN_AMOUNT <= amount <= payments.MAX_AMOUNT:
            line = f'Fee {payments.fee(amount):,} cr: {amount+payments.fee(amount):,} cr total. Unused codes refund after 7 days.'
        else:
            line = 'Fee 1%, at least 1 cr. Unused codes refund after 7 days, minus the fee.'
        d.text(45,585,line,(135,175,185))
        if self.last_payment_code: d.text(560,543,'Your code: '+self.last_payment_code,GOLD)
        d.text(45,615,'TAB or click: switch box. ESC saves and closes.',dim)

    def cargo_sales(self):
        """For the cargo screen: what the hold is worth at here and at every world a full tank reaches.
        Returns (rows, stops). rows: (good, tonnes, paid a tonne, local sale or None, best (price, world) or None).
        stops: up to three (world, value of the whole load there, its profit over what you paid, fuel to get there),
        best first. Prices are the latest known; a solar flare blanks the remote ones."""
        p = self.p
        here = None if p.deep_space else p.system
        remote = [] if solar_flare() else self.systems_in_range(FUEL_CAPACITY)
        rows = []
        for good,tonnes in enumerate(p.cargo):
            if tonnes <= 0: continue
            paid = p.cargo_paid[good]//tonnes
            local = quote(here,good,False) if here is not None else None
            offers = [(quote(j,good,False),j) for j in remote]
            rows.append((good,tonnes,paid,local,max(offers) if offers else None))
        stops = []
        if rows:
            cost = sum(p.cargo_paid[g] for g,*_ in rows)
            for j in ([here] if here is not None else [])+remote:
                value = sum(quote(j,g,False)*t for g,t,*_ in rows)
                fuel = 0. if j == here else self.jump_fuel_to(dict(position=coordinates(j),system=j))
                stops.append((j,value,value-cost,fuel))
            stops.sort(key=lambda s: (-s[1],s[3]))
        return rows,stops[:3]

    def draw_cargo(self):
        d,p = self.d,self.p
        dim = (135,175,185)
        where = 'DEEP SPACE' if p.deep_space else ('DOCKED AT ' if self.session_mode() == 'market' else 'NEAR ')+SYSTEMS[p.system][0].upper()
        d.text(35,85,f'CARGO HOLD / {sum(p.cargo)}/{crates(p.capacity)} / {where}',GOLD)
        rows,stops = self.cargo_sales()
        if not rows:
            d.text(35,140,'The hold is empty.')
            d.text(35,175,'Buy at a market. BEST SALE shows where it sells best.',dim)
            d.text(35,620,'7 or Return goes back.',dim)
            return
        for x,label in [(35,'COMMODITY'),(245,'QTY'),(292,'PAID EACH'),(403,'HERE'),(470,'BEST SALE'),(720,'+/crate'),(815,'PROFIT')]:
            d.text(x,130,label)
        flare = solar_flare()
        for i,(good,tonnes,paid,local,best) in enumerate(rows):
            y = 165+i*28
            d.text(35,y,GOODS[good]+(' *' if good in ILLEGAL else ''))
            d.text(245,y,str(tonnes)); d.text(292,y,str(paid))
            d.text(403,y,'-' if local is None else str(local),(120,220,140) if local is not None and local > paid else GREEN)
            if flare: d.text(470,y,static(random.randint(3,11)),(120,140,150)); continue
            if best is None: d.text(470,y,'none in range',dim); continue
            price,world = best
            margin = price-paid
            tint = (120,220,140) if margin > 0 else (200,120,110)
            d.text(470,y,f'{price:>4} {SYSTEMS[world][0]}',tint)
            d.text(720,y,f'{margin:+d}',tint); d.text(815,y,f'{margin*tonnes:+,} cr',tint)
        y = 185+len(rows)*28
        if flare:
            d.text(35,y,f'SOLAR FLARE: no price signal from other worlds for about {math.ceil(flare/60)} min.',(220,110,80))
        else:
            d.text(35,y,'BEST STOPS FOR THE WHOLE LOAD',GOLD)
            for i,(world,value,profit,fuel) in enumerate(stops):
                line = (f'{i+1}. {SYSTEMS[world][0]:<10} {value:>6,} cr  ({profit:+,} cr)  '
                        +('here' if world == (None if p.deep_space else p.system) else f'{litres(fuel)} fuel'+('' if fuel <= p.fuel else ' - refuel first')))
                d.text(35,y+32+i*30,line,(120,220,140) if profit > 0 else (200,120,110))
        d.text(35,590,f'Fuel {tank_text(p.fuel)}. Latest known prices. * contraband pays Crymto.',dim)
        d.text(35,620,'7 or Return goes back.',dim)

    def draw_trades(self):
        d,log = self.d,self.p.trade_log
        d.text(35,85,'MONEY / STATEMENT',GOLD)
        if not log:
            d.text(45,160,'Nothing yet. All money in and out appears here.')
            return
        sells = [e for e in log if e['side'] == 'sell']
        money_in = sum(e['price'] for e in log if e['side'] in ('sell','in') and e['unit'] == 'cr')
        money_out = sum(e['price'] for e in log if e['side'] in ('buy','out') and e['unit'] == 'cr')
        d.text(45,125,f'Last {len(log)} entries. In {money_in:,} cr, out {money_out:,} cr. Profit on sales: {sum(e["profit"] for e in sells if e["unit"] == "cr"):+,} cr.',(135,175,185))
        d.text(45,165,f'{"WHEN":<12} {"WHERE":<10} {"TYPE":<5} {"ITEM":<15} {"IN":>10} {"OUT":>10} {"PROFIT":>10} {"BALANCE":>11}',GOLD)
        newest = list(reversed(log))
        page = newest[self.trades_page*14:(self.trades_page+1)*14]
        for i,e in enumerate(page):
            when = time.strftime('%d %b %H:%M',time.localtime(e['time']))
            amount = f'{e["price"]:,} {e["unit"]}'
            incoming = e['side'] in ('sell','in')
            money_in,money_out = (amount,'') if incoming else ('',amount)
            profit = f'{e["profit"]:+,} {e["unit"]}' if e['side'] == 'sell' else ''
            balance = f'{e["balance"]:,} {e["unit"]}' if 'balance' in e else ''
            kind = {'buy':'BUY','sell':'SELL','in':'EARN','out':'PAID'}[e['side']]
            item = GOODS[e['good']] if e['side'] in ('buy','sell') else e['what']
            if e['side'] == 'sell': color = (120,220,140) if e['profit'] > 0 else RED if e['profit'] < 0 else GREEN
            else: color = (120,220,140) if e['side'] == 'in' else (225,190,130) if e['side'] == 'out' else GREEN
            d.text(45,200+i*27,f'{when:<12} {SYSTEMS[e["system"]][0]:<10} {kind:<5} {item:<15} {money_in:>10} {money_out:>10} {profit:>10} {balance:>11}',color)
        pages = max(1,math.ceil(len(log)/14))
        d.text(45,595,f'Page {self.trades_page+1} of {pages}. UP older, DOWN newer. BACKSPACE back.',(135,175,185))

    REPORT_ROWS = (('trade','Trading profit'),('bounty','Bounties'),('jobs','Jobs and assists'),('running','Fuel, repairs, services'),
                   ('fines','Fines and seizures'),('rescue','Rescue fees'),('destroyed','Ship destroyed'),('herbert','Herbert'))

    def draw_reports(self):
        d,p = self.d,self.p
        period = ('today','week','all')[self.report_period]
        title = ('TODAY','LAST 7 DAYS','ALL TIME')[self.report_period]
        d.text(35,85,'MONEY / REPORTS / '+title,GOLD)
        bucket = ledger_period(p.ledger,period)
        m = ledger_metrics(bucket)
        dim = (135,175,185)
        d.text(45,125,'Where your money came from and went',GOLD)
        rows = [(key,label) for key,label in self.REPORT_ROWS if key != 'herbert' or bucket.get(key)]   # his line once he has one
        pitch = 27 if len(rows) <= 7 else 24
        for i,(key,label) in enumerate(rows):
            value = bucket.get(key,0)
            if key == 'destroyed' and bucket.get('deaths'): label += f' ({bucket["deaths"]:.0f}x)'
            d.text(45,160+i*pitch,f'{label:<26}{value:>+12,.0f} cr',RED if value < 0 else (120,220,140) if value > 0 else GREEN)
        d.line(45,352,530,352)
        d.text(45,360,f'{"Net earnings":<26}{m["net"]:>+12,.0f} cr',GOLD)
        d.text(45,395,f'{"Equipment and training":<26}{bucket.get("equipment",0):>+12,.0f} cr',dim)
        if bucket.get('contraband'): d.text(45,422,f'{"Contraband profit":<26}{bucket["contraband"]:>+11,.0f} CYM',dim)
        hours = int(m['hours']); minutes = int((m['hours']-hours)*60)
        d.text(45,449,f'Played {hours}h {minutes:02d}m, {bucket.get("trips",0):.0f} trips.',dim)

        d.text(580,125,'Compared with the average skipper',GOLD)
        d.text(580,160,f'{"":<20}{"YOU":>11}{"AVERAGE":>12}',GOLD)
        info = (self.report_averages or {}).get(period) if isinstance(self.report_averages,dict) else None
        average = info.get('average') if isinstance(info,dict) and isinstance(info.get('average'),dict) else None
        def fmt(v, scale=1): return '-' if v is None else f'{v*scale:,.0f}' if scale == 1 else f'{v*scale:,.1f}'
        rows = (('Net per hour','net_hr',1),('Trading per hour','trade_hr',1),('Trading per trip','trade_trip',1),('Losses per hour','loss_hr',1),('Ships lost per 10h','deaths_hr',10))
        for i,(label,key,scale) in enumerate(rows):
            d.text(580,195+i*27,f'{label:<20}{fmt(m[key],scale):>11}{fmt(average.get(key) if average else None,scale):>12}')
        if average is None:
            if isinstance(info,dict): note = f'Averages need {REPORT_MIN_COMMANDERS} skippers with 10+ minutes this period ({info.get("commanders",0)} so far).'
            elif self.market_client is None: note = 'Averages need an online connection.'
            else: note = 'Averages coming from the server.'
            for j,line in enumerate(textwrap.wrap(note,44)): d.text(580,340+j*25,line,dim)
        else: d.text(580,340,f'Average of {info["commanders"]} skippers.',dim)

        d.line(35,488,35+BOX_W,488)
        y = 500
        for line in report_verdict(bucket,average):
            for part in textwrap.wrap(line,90):
                if y > 610: break
                d.text(45,y,part,GOLD); y += 25
        d.text(45,630,'LEFT / RIGHT: period. Records from v0.9.2. BACKSPACE back.',dim)

    def draw_notepad(self):
        d = self.d
        d.text(35,85,'NOTES',GOLD)
        d.rect(35,130,BOX_W,465,GREEN)
        lines = []
        for paragraph in self.p.notes.split('\n'): lines.extend(textwrap.wrap(paragraph,89) or [''])
        self.notes_scroll = max(0,min(self.notes_scroll,max(0,len(lines)-17)))
        end = len(lines)-self.notes_scroll
        shown = lines[max(0,end-17):end]
        for i,line in enumerate(shown):
            if self.notes_scroll == 0 and i == len(shown)-1: self.text_cursor(45,140+i*25,line,(160,225,213))
            else: d.text(45,140+i*25,line)
        d.text(35,615,f'{len(self.p.notes)}/4000 characters. Arrows scroll; ENTER new line.')

    def open_hub(self, target):
        base = self.session_mode()
        if base not in ('market','flight','cruise','dead'):
            self.message = 'Wait for transit to finish.'
            return
        if self.mode == target:
            self.mode = getattr(self,target+'_return')
            return
        setattr(self,target+'_return',base)
        self.mode = target
        self.keys.clear()
        self.release_mouse()
        self.alert = None

    def open_navigation(self):
        if self.mode == 'map':
            self.mode = self.map_return
            self.map_input = ''
            return
        base = self.session_mode()
        if base not in ('market','flight','cruise'):
            self.message = 'Nav works docked or flying.'
            return
        self.mode = base
        self.key(ord('g'))

    def engineering_location(self):
        """'market' when docked, otherwise the flight mode, however the engineering screen was reached
        (key 8 works from the trade log, money, help and other screens)."""
        place = self.vms_return if self.engineering_return == 'vms' else self.engineering_return
        if place in ('market','outfit'): return place
        mode,self.mode = self.mode,place
        try: return self.session_mode()
        finally: self.mode = mode

    def draw_vms(self):
        d,p = self.d,self.p
        d.text(35,85,'VMS / VESSEL MANAGEMENT SYSTEM',GOLD)
        for i,line in enumerate([f'Hull {p.hull:.0f}% / Shields {self.shield:.0f}%',
                                 f'Fuel {tank_text(p.fuel)}',
                                 f'Cargo {crates(sum(p.cargo))} aboard / {hold_text(p)} / Mass {p.mass_factor:.2f}',
                                 f'Maintenance wear {p.maintenance:.0f}% / Flights since service {p.flights_since_service}',
                                 f'Front laser: {LASER_NAMES[p.laser]} / Rear: '+(LASER_NAMES[p.rear_laser] if 'rear' in p.equipment else 'no mount'),
                                 f'AGMs {p.missiles}/{MAX_MISSILES} / Mines {p.mines}/{MAX_MINES}',
                                 f'Engineering level {p.engineering_level}/5 / Workshop XP {p.workshop_xp}']):
            d.text(45,145+i*35,line)
        modules = ', '.join(label for key,label,*_ in EQUIPMENT if key in p.equipment) or 'Standard starter equipment'
        d.text(45,405,'FITTED EQUIPMENT',GOLD)
        for i,line in enumerate(textwrap.wrap(modules,90)[:3]): d.text(45,440+i*25,line)
        if self.vms_return == 'market':
            d.text(45,535,f'Fuel {fuel_price_text(fuel_price(p.system))} (sells for {fuel_price_text(fuel_price(p.system)*3//4)}). Refill {p.fuel_cost()} cr / Service {p.service_cost()} cr')
        else:
            d.text(45,535,'Dock for fuel, repairs and fitting. Field engineering: 8.')
        d.text(45,625,'BACKSPACE back. 1 Nav. 8 Engineering. D Licence. N Registry.')

    def open_utility(self, target):
        if target == 'help':
            if self.mode == 'help': self.mode = self.help_return
            else: self.help_return,self.mode = self.mode,'help'
        elif target == 'notes':
            self.notes_return,self.mode = self.mode,'notes'
        elif target == 'rename':
            if getattr(self,'remote_save',None) is not None: self.message = self.RENAME_ONLINE
            else: self.rename_return,self.mode = self.mode,'rename'
        elif target == 'intro':
            self.intro_return,self.mode,self.intro_page = self.mode,'intro',0
            self.intro_name_skipped = False
        elif target == 'updates':
            self.update_return,self.mode = self.mode,'updates'
        elif target == 'feedback':
            self.feedback_return,self.mode = self.mode,'feedback'
        elif target == 'menu':
            self.menu_return,self.mode = self.mode,'menu'
        self.keys.clear()
        self.release_mouse()
        self.alert = None

    RENAME_ONLINE = 'Online, rename at the STA registry: VMS, then N.'

    def menu_actions(self):
        return [
            ('Quit',self.request_exit),   # was the top bar's Quit; it saves first, like Esc
            ('Controls',lambda:self.open_utility('help')),
            ('Notes',lambda:self.open_utility('notes')),
            ('Report a bug / Ctrl+0',lambda:self.open_utility('feedback')),
            ('Check updates',lambda:self.open_utility('updates')),
            ('Fullscreen / Ctrl+M',self.mouse_fullscreen),
            ('Alarm sound: '+('On' if self.alarm_sound else 'Off'),self.toggle_alarm_sound),
            ('Skipper name',lambda:self.open_utility('rename')),
            ('Introduction',lambda:self.open_utility('intro'))]

    def choose_menu_action(self, index):
        self.mode = self.menu_return
        self.menu_actions()[index][1]()

    MENU_ITEM_W = (BOX_W-20)//2   # two columns across the content area

    def menu_item_position(self, i):
        return 35+(i%2)*(self.MENU_ITEM_W+20),200+(i//2)*88

    def draw_menu(self):
        d = self.d
        d.text(35,85,'GAME MENU',GOLD)
        d.text(35,125,'UP / DOWN select. ENTER open. BACKSPACE back. ESC saves and closes.')
        remote = getattr(self,'remote_save',None)
        status_color = RED if remote and remote.conflicted else GOLD if remote and 'unavailable' in remote.status else GREEN
        if remote and remote.update_required: status_color = GOLD
        d.text(35,155,(remote.update_required or remote.status) if remote else 'Offline game: saved here, never counts online.' if self.unsaved else 'Offline game: saved on this laptop.',status_color)
        presence = getattr(self,'presence',None)
        if presence: d.text(35,180,presence.status+(' · '+self.market_client.status if self.market_client else ''),(140,185,255))
        descriptions = ['Save current state and close','Keys and flight help','Your private notes','Bug reports and suggestions','Check for game updates','Toggle display size','Danger beeps','Your status panel name','The opening pages']
        for i,description in enumerate(descriptions):
            x,y = self.menu_item_position(i)
            d.text(x+10,y+42,description,(135,175,185))

    def text_cursor(self, x, y, text, color=GOLD):
        """Typed text with a flashing solid block cursor after it, like an old terminal."""
        self.d.text(x,y,text,color)
        if int(time.monotonic()*2)%2 == 0: self.d.fill(x+len(text)*11+1,y+2,10,20,color)

    def typing(self):
        return bool(self.active_text_field()) or (self.mode == 'map' and self.map_input)

    def keyboard(self, k, ctrl=False):
        """A key from the keyboard: the key map above, then the game's own handlers."""
        self.swallow_text = None
        story = getattr(self,'story',None)
        if story and story['kind'] == 'notice' and k == 13 and not ctrl: return self.close_story()   # Enter closes a message
        # Herbert's panel takes Tab/Left/Right/Enter; any other key closes it and carries on (not while typing).
        if not (self.comms_typing_now() or self.typing() or self.inbox_busy()) and self.herbert_panel_key(k, ctrl): return
        # Typing: nothing reaches the ship or screens, except Escape, the global save-and-close.
        if self.comms_typing_now() and k != 27: return self.comms_key(k, ctrl)
        if k == 13 and not ctrl and self.comms_shown(): return self.start_comms_typing()
        if k != 27 and self.inbox_blocks_input(): return
        if ctrl and k == ord('0'): return self.toggle_feedback()
        if ctrl and k == ord('5'): return self.toggle_comms_page()
        if ctrl and k == ord('t') and self.mode in ('flight','cruise') and self.middle.page == 'target' and self.targeted_pilot() is not None:
            return self.report_target_name()   # not R: that is the docking clearance in flight
        if self.mode == 'comms' and not ctrl and self.comms_page_key(k): return
        if k == 27 or self.typing(): return self.key(k)   # Esc, and typing into text fields, as before
        if k == ord('p') and not ctrl and self.comms_shown(): return self.cycle_comms_priority()
        if not ctrl and k in MIDDLE_KEYS and self.mode in COCKPIT_MODES: return self.middle_key(k)
        if k == F11: return self.key(ord('3'))             # full screen
        if ctrl and k == ord('l') and self.mode in ('flight','cruise'): return self.toggle_radar_range()
        if ctrl and k == ord('h') and self.mode in COMMS_STRIP_MODES+('map',): return self.call_herbert()
        if ctrl:
            legacy = ANY_CTRL.get(k) or (FLIGHT_CTRL.get(k) if self.mode in ('flight','cruise') else None)
            return self.key(legacy) if legacy is not None else None
        if ord('0') <= k <= ord('9'): return self.open_screen(k-ord('0'))
        if k == ord('x') and self.mode in ('flight','cruise'): return self.silence_alarm()
        if k == ord('a') and self.mode in ('flight','cruise'): return self.toggle_alarm_sound()   # the cockpit's alarm switch
        letters = {**RETIRED, **SCREEN_LETTERS.get(self.mode, {})}
        legacy = letters.get(k, k)
        if legacy is not None: return self.key(legacy)

    def open_screen(self, n):
        """The number row: the same screen from anywhere (pressing it again goes back)."""
        if self.mode == 'menu':
            # 4 closes the menu; another number closes it and opens that screen, as if from where you were.
            self.mode = self.menu_return
            if n == 4: return
        if self.mode in HOLD_SCREENS: return
        self.alert = None
        if n == 0:   # home: the market when docked, the cockpit when flying
            base = self.session_mode()
            if base in ('market','flight','cruise'): self.mode = base; self.keys.clear()
        elif n == 1: self.key(ord('g')) if self.mode == 'launch_warning' else self.open_navigation()
        elif n == 2: self.open_hub('vms')
        elif n == 3: self.open_hub('money')
        elif n == 4:
            self.menu_return,self.mode = self.mode,'menu'
            self.release_mouse(); self.keys.clear()
        elif n == 5:
            if self.mode == 'comms': self.leave_comms_page()
            elif self.mode in COMMS_PAGE_MODES: self.select_page('comms')
            elif self.session_mode() in ('flight','cruise'):   # flying, on another screen: the cockpit's Comms page
                self.mode = self.session_mode(); self.keys.clear(); self.select_page('comms')
            else: self.toggle_comms_page()   # docked: the full page, as Ctrl+5 (5 again comes back here)
        elif n == 6:
            if self.mode == 'trades': self.mouse_back(); return
            if self.mode != 'money': self.open_hub('money')
            if self.mode == 'money': self.trades_page,self.mode = 0,'trades'
        elif n == 7:
            if self.mode == 'cargo': self.mode = self.cargo_return
            else: self.cargo_return,self.mode = self.mode,'cargo'; self.keys.clear()
        elif n == 8:
            if self.mode == 'engineering': self.mode = self.engineering_return
            else: self.engineering_return,self.mode = self.mode,'engineering'; self.keys.clear()
        elif n == 9:
            if self.mode == 'help': self.mode = self.help_return
            else: self.help_return,self.mode = self.mode,'help'; self.keys.clear()

    # ---- the middle screen: seven pages the pilot picks; a page that needs you lights in the mode list
    def middle_key(self, k):
        if MIDDLE_KEYS[k]: return self.turn_page(MIDDLE_KEYS[k])
        if not self.middle.jump(): self.message = 'No page is lit. [ and ] turn pages.'
        self.page_turned()

    def turn_page(self, delta):
        self.middle.step(delta)
        self.page_turned()

    def select_page(self, page):
        self.middle.select(page)
        self.page_turned()

    def page_turned(self):
        """Typing ends with the Comms page gone; on it, what it shows has been read."""
        if self.comms_shown(): self.comms.mark_read()
        elif self.comms_typing: self.comms_typing,self.comms_line = False,''

    def middle_conditions(self):
        """What lights each page, worked out every tick: Combat while a hostile is attacking or the alarm sounds;
        Comms on an unread direct message, Mayday or Pan-Pan; Docking within station control range, or cleared."""
        near = (self.mode == 'flight' and not self.p.deep_space
                and math.sqrt(sum(v*v for v in self.station)) <= cockpit.DOCKING_RANGE)
        return dict(combat=bool(self.mode in COCKPIT_MODES and (self.enemy is not None or self.enemy_shot or self.alarm)),
                    # Herbert's guidance is on the message line; only his first call lights Comms.
                    comms=self.comms.needs_you(quiet_senders=('HERBERT',),always=(herbert.CALL_LINE,)),
                    docking=bool(near or self.dock_clearance > 0))

    def update_middle(self):
        self.middle.update(self.middle_conditions())

    # ---- the communicator panel (5) and the radio voices that land in it
    def comms_panel_open(self):
        """The docked side panel is showing."""
        return self.comms_panel and self.mode in COMMS_PANEL_MODES

    def comms_shown(self):
        """The comms log is on screen where it can be typed into: the docked panel, the Comms page in flight, or the
        full page's Log tab (unless a number is being typed on it)."""
        return (self.comms_panel_open() or (self.mode in COMMS_PAGE_MODES and self.middle.page == 'comms')
                or (self.mode == 'comms' and self.comms_tab == 1 and not self.comms_number_typing))

    def comms_typing_now(self):
        return self.comms_typing and self.comms_shown()

    def toggle_comms_panel(self):
        self.comms_panel = not self.comms_panel
        self.comms_typing,self.comms_line = False,''
        if self.comms_panel: self.comms.mark_read()

    def start_comms_typing(self):
        self.comms_typing,self.comms_line = True,''
        self.keys.clear()   # a key held for flight lets go: from here keys type
        self.release_mouse()

    def comms_key(self, k, ctrl=False):
        """A key while typing into the panel. Printable keys arrive as text input; none of them flies the ship."""
        self.keys.discard(k)
        if ctrl: return   # Ctrl+V and friends come as clipboard events
        selected = self.text_selection_all and self.text_selection_mode == self.mode
        if k == 13: self.send_comms()
        elif k == TAB: self.cycle_comms_channel()
        elif k == 8:
            if not self.comms_line: self.comms_typing = False   # Backspace on an empty line stops typing
            self.comms_line = '' if selected else self.comms_line[:-1]
            self.text_selection_all = False

    def comms_contacts(self):
        return [c['number'] for c in self.comms.contact_list() if comms_number(c.get('number'))]

    def cycle_comms_channel(self):
        """Tab: channel 16, then each contact in turn."""
        order = ['ch16']+self.comms_contacts()
        current = order.index(self.comms_channel) if self.comms_channel in order else 0
        self.comms_channel = order[(current+1)%len(order)]

    def cycle_comms_priority(self):
        order = [name for name,_ in COMMS_PRIORITIES]
        at = order.index(self.comms_priority) if self.comms_priority in order else 0
        self.comms_priority = order[(at+1)%len(order)]

    def comms_priority_label(self):
        return dict(COMMS_PRIORITIES).get(self.comms_priority,'ROUTINE')

    def comms_channel_label(self, channel=None):
        channel = self.comms_channel if channel is None else channel
        if channel == 'ch16': return 'CH16'
        name = next((c.get('name') for c in self.comms.contact_list() if c.get('number') == channel), None)
        return f'{name} {channel}' if type(name) is str and name else channel

    def send_comms(self):
        """Enter on the type line. The line is cleared only once the message is queued, so a refusal keeps it to fix."""
        if not self.comms_line.strip():
            self.comms_typing,self.comms_line = False,''
            return
        if self.transmit(self.comms_line) or getattr(self,'presence',None) is None: self.comms_typing,self.comms_line = False,''

    def transmit(self, text):
        """Queue `text` to the panel's channel with a local YOU echo; True when it is on its way."""
        if getattr(self,'presence',None) is None:
            self.message = 'COMMS: offline game. Nothing is sent.'
            return False
        if self.comms_channel != 'ch16' and self.comms_channel not in self.comms_contacts():
            # Never fall back to channel 16 with a private line: say so, and start from channel 16 next time.
            self.message = f'COMMS: {self.comms_channel} is no longer a contact.'
            self.comms_channel = 'ch16'
            return False
        priority = self.comms_priority if self.comms_priority in dict(COMMS_PRIORITIES) else 'routine'
        try: self.comms.queue(self.comms_channel,text,priority)
        except ValueError as error:
            self.message = 'COMMS: '+str(error)
            return False
        import comms
        self.comms.local('YOU',comms.clean_text(text),priority,channel=self.comms_channel)   # your own line, in the log
        self.comms.mark_read()
        if priority in ('distress','urgency'): self.comms_priority = 'routine'
        self.licence_skill('comms')
        self.check_flight_radio()
        return True

    def comms_callsign(self):
        """What the radio calls you: your ship number once the server has issued one, else your commander name."""
        number = self.comms.view()['number']
        return number if comms_number(number) else self.commander_name()

    def radio(self, sender, priority='routine', text=None):
        """A radio voice in the comms log: `text`, or today's message line without its CAPS: prefix, spoken with
        procedure words ("RD-4471, this is Corvant Control. ... Over."). The cockpit message line is left as it is."""
        if text is None:
            text = self.message
            head,sep,rest = text.partition(': ')
            if sep and head.isupper(): text = rest
        self.comms.local(sender,self.procedure(sender,priority,text),priority)

    def procedure(self, sender, priority, text):
        if sender == 'DSC': return text   # a digital alert, not a voice
        text = text.strip()
        text = text[:1].upper()+text[1:]
        if text and text[-1] not in '.!?': text += '.'
        world = SYSTEMS[self.p.system][0]
        speaker = {'STATION CONTROL':f'{world} Control','POLICE':f'{world} Police','UNKNOWN SHIP':'unknown vessel',
                   'DISABLED SHIP':'disabled vessel'}.get(sender)
        if speaker is None: speaker = sender.title() if not sender.startswith('TRADER ') else 'freighter '+sender[7:].title()
        call = {'distress':'MAYDAY, MAYDAY, MAYDAY. ','urgency':'PAN-PAN, PAN-PAN, PAN-PAN. ',
                'safety':'Sécurité, Sécurité, Sécurité. '}.get(priority,'')
        return f'{call}{self.comms_callsign()}, this is {speaker}. {text} Over.'

    def comms_rows(self, message, width=COMMS_WRAP):
        """A message as rows: who it is from, then its text wrapped to `width` (the panel's by default)."""
        sender = message.get('sender_name') if type(message.get('sender_name')) is str else ''
        number = message.get('sender_number')
        channel = message.get('channel')
        if sender == 'YOU' and number is None: who = 'YOU > '+self.comms_channel_label(channel if type(channel) is str else 'ch16')   # a pilot's row always has a number
        else: who = (sender or '?')+(' '+number if comms_number(number) else '')
        text = message.get('text') if type(message.get('text')) is str else ''
        text = ''.join(c if c.isprintable() else ' ' for c in text)
        who = ''.join(c if c.isprintable() else ' ' for c in who)
        return textwrap.wrap(f'{who}: {text}',width,break_long_words=True) or [who]

    def comms_color(self, message):
        if message.get('priority') in ('distress','urgency'): return RED
        if message.get('priority') == 'safety': return GOLD
        if message.get('sender_name') == 'YOU' and message.get('sender_number') is None: return (135,175,185)
        return DIRECT_COLOR if message.get('channel') == 'direct' else GREEN

    def panel_button(self, x, y, w, label, action, into=None):
        d = self.d
        d.fill(x,y,w,24,(13,35,46))
        d.rect(x,y,w,24,(55,125,135))
        d.text(x+6,y+1,label,GREEN)
        (self.panel_buttons if into is None else into).append((x,y,w,24,action))

    def quick_reply(self, text):
        self.transmit(text)

    def draw_comms_panel(self, view):
        d = self.d
        x,y,w,h = COMMS_PANEL
        self.panel_buttons = []
        d.fill(x,y,w,h,(6,14,24))
        d.rect(x,y,w,h,(55,125,135))
        number = view['number'] if comms_number(view['number']) else ('offline' if getattr(self,'presence',None) is None else 'no number')
        d.text(x+10,y+6,'COMMS  '+number,GOLD)
        self.panel_button(x+w-112,y+4,104,'Full page',self.toggle_comms_page)
        word = self.comms_priority_label()
        d.text(x+10,y+30,('TO '+self.comms_channel_label())[:COMMS_WRAP+1-len(word)],DIRECT_COLOR if self.comms_channel != 'ch16' else GREEN)
        word_x = x+w-10-len(word)*11
        d.text(word_x,y+30,word,RED if self.comms_priority in ('distress','urgency') else GOLD if self.comms_priority == 'safety' else (135,175,185))
        self.panel_buttons.append((word_x-4,y+28,len(word)*11+8,24,self.cycle_comms_priority))   # click it to step on, like P
        d.line(x+8,y+56,x+w-8,y+56)
        top,bottom,step = y+62+self.draw_herbert_controls(x,y+60),y+h-154,22
        rows = []
        for message in view['messages'][-COMMS_PANEL_LINES:]:
            color = self.comms_color(message)
            rows += [(row,color) for row in self.comms_rows(message)]
        rows = rows[-((bottom-top)//step):]   # newest at the bottom; long ones push the oldest off the top
        if not rows: d.text(x+10,top,'No messages yet.',(135,175,185))
        for i,(row,color) in enumerate(rows): d.text(x+10,top+i*step,row,color)
        for i,(label,text) in enumerate(COMMS_QUICK):
            self.panel_button(x+10+(i%2)*144,y+h-150+(i//2)*28,136,label,lambda text=text:self.quick_reply(text))
        if view['errors']: d.text(x+10,y+h-88,str(view['errors'][-1])[:COMMS_WRAP],RED)
        d.line(x+8,y+h-62,x+w-8,y+h-62)
        if self.comms_typing_now():
            self.text_cursor(x+10,y+h-56,'> '+self.comms_line[-(COMMS_WRAP-3):])
            d.text(x+10,y+h-30,'ENTER sends, TAB channel' if self.comms_line else 'BACKSPACE stops typing',(135,175,185))
        else:
            d.text(x+10,y+h-56,'ENTER types, P priority',GREEN)
            d.text(x+10,y+h-30,'5 closes, Ctrl+5 full page',(135,175,185))

    # ---- the full comms page (Ctrl+5)
    def toggle_comms_page(self):
        if self.mode == 'comms': return self.leave_comms_page()
        if self.mode in HOLD_SCREENS or self.mode == 'menu': return
        view = self.comms.view()
        unread,messages = view['unread'],view['messages']
        # Remember where the unread ones start before the page marks them read: the Unread filter shows them.
        self.comms_unread_after = (messages[-min(unread,len(messages))]['n'] if unread and messages
                                   else (messages[-1]['n']+1 if messages else 1))
        self.comms.mark_read()
        self.comms_return,self.mode = self.mode,'comms'
        self.comms_typing,self.comms_line = False,''
        self.comms_number_typing,self.comms_number_text = False,''
        self.comms_log_select = 0
        if self.comms_tab not in self.comms_tabs(view): self.comms_tab = 1
        self.alert = None
        self.keys.clear()
        self.release_mouse()

    def leave_comms_page(self):
        self.mode = self.comms_return if self.comms_return != 'comms' else 'market'
        self.comms_number_typing,self.comms_number_text = False,''
        self.keys.clear()

    def comms_tabs(self, view):
        return [1,2,3,4,5]+([6] if view.get('key') is True else [])

    def comms_set_tab(self, n):
        self.comms_tab,self.comms_select,self.comms_log_select = n,0,0
        self.comms_number_typing = False

    def comms_page_key(self, k):
        """A key on the comms page: True when the page used it. 1-6 pick tabs here; 0, 7, 8 and 9 still open screens."""
        if k == 27: return False   # Escape saves and closes, as everywhere
        if self.comms_number_typing:
            if k == 13: self.send_contact_request()
            elif k == 8:
                selected = self.text_selection_all and self.text_selection_mode == self.mode
                if not self.comms_number_text: self.comms_number_typing = False   # Backspace on an empty field cancels
                self.comms_number_text = '' if selected else self.comms_number_text[:-1]
                self.text_selection_all = False
            return True   # printable keys arrive as text input
        if k == 8:
            self.leave_comms_page()
            return True
        if k in (ord('0'),ord('7'),ord('8'),ord('9')): return False
        view = self.comms.view()
        if k == ord('5'): return False   # 5 goes back, as it opened the page (the Info tab is a click)
        if ord('1') <= k <= ord('6'):
            if k-ord('0') not in self.comms_tabs(view): return False   # 6 is the Ledger, as on every screen
            self.comms_set_tab(k-ord('0'))
            return True
        if self.comms_tab == 1:
            if k in (LEFT,RIGHT): self.comms_set_filter((self.comms_filter+(1 if k == RIGHT else -1))%len(COMMS_FILTERS))
            elif k == UP: self.comms_log_select += 1
            elif k == DOWN: self.comms_log_select = max(0,self.comms_log_select-1)
            elif k == ord('r'): self.comms_report_selected(view)
            elif k == ord('c'): self.comms_set_filter(COMMS_FILTERS.index('Contact'),cycle=True)
            elif k == ord('p'): self.cycle_comms_priority()
        elif self.comms_tab == 2:
            rows = [row for row in self.comms_contact_rows(view) if row['actions']]
            if k in (UP,DOWN) and rows: self.comms_select = (self.comms_select+(1 if k == DOWN else -1))%len(rows)
            elif k == ord('n'): self.start_number_typing()
            elif rows:
                row = rows[min(self.comms_select,len(rows)-1)]
                if k == 13: row['actions'][0][1]()   # Enter does the row's first button
                else: next((action() for label,action in row['actions'] if k == ord(label[0].lower())),None)
        elif self.comms_tab == 3:
            if k == 13: self.acknowledge_selected_call()
        return True

    def start_number_typing(self):
        self.comms_number_typing,self.comms_number_text = True,''
        self.swallow_text = 'n'   # the key that opened the field may also arrive as text

    def send_contact_request(self):
        text = self.comms_number_text.strip().upper()
        number = 'RD-'+text if text.isdigit() else text
        if not comms_number(number):
            self.message = 'COMMS: a ship number is RD- and four digits, e.g. RD-4471.'
            return
        if self.comms_act('request',f'COMMS: contact request sent to {number}.',number=number):
            self.comms_number_typing,self.comms_number_text = False,''

    def comms_act(self, do, done, **fields):
        """A contact action for the server; `done` is said when it is queued. False when it cannot be sent."""
        if getattr(self,'presence',None) is None:
            self.message = 'COMMS: offline game. Nothing is sent.'
            return False
        try: self.comms.act(do,**fields)
        except ValueError as error:
            self.message = 'COMMS: '+str(error)
            return False
        self.message = done
        return True

    def comms_nearby(self):
        """Pilots you may offer your number to, by the presence roster: docked at your station, or flying in this
        system within hail range (the server's rule). [(roster id, name, metres or None when docked, pilot number or None)]"""
        presence = getattr(self,'presence',None)
        snapshot = getattr(presence,'snapshot',None) if presence is not None else None
        if type(snapshot) is not dict or type(snapshot.get('players')) is not list: return []
        mine = self.presence_state()
        if mine['mode'] not in ('docked','flight'): return []
        found = []
        for player in snapshot['players']:
            if type(player) is not dict or type(player.get('id')) is not int or player['id'] == snapshot.get('you'): continue
            if player.get('system') != self.p.system or player.get('mode') != mine['mode']: continue
            name = player.get('name') if type(player.get('name')) is str else '?'
            name = ''.join(c for c in name if c.isprintable())[:24]
            number = player.get('number') if comms_number(player.get('number')) else None
            if mine['mode'] == 'docked':
                found.append((player['id'],name,None,number))
                continue
            position = player.get('position')
            if type(position) is not list or len(position) != 3 or any(type(v) not in (int,float) for v in position): continue
            reach = math.dist(mine['position'],position)
            if reach <= COMMS_HAIL_RANGE: found.append((player['id'],name,reach,number))
        return found

    def comms_contact_rows(self, view):
        """The Contacts tab, top to bottom: dicts with text and actions [(label, callable)]; headings have none."""
        rows = []
        def head(text): rows.append(dict(text=text,actions=[],head=True))
        def note(text): rows.append(dict(text=text,actions=[],head=False))
        def clean(value, limit=24): return ''.join(c for c in value if c.isprintable())[:limit] if type(value) is str else '?'
        contacts = [c for c in view['contacts'] if comms_number(c.get('number'))]
        if self.tutor.can_call():
            head('ON THE RADIO')
            rows.append(dict(text='HERBERT  old hauler, on the radio',actions=[('Call',self.call_herbert)]))
        head('CONTACTS')
        for c in contacts:
            number,name = c['number'],clean(c.get('name'))
            rows.append(dict(text=f'{name}  {number}',number=number,name=name,actions=[('Block',lambda n=number,m=name:self.comms_block(n,m)),
                                                                ('Report',lambda n=number:self.comms_report(n,view))]))
        if not contacts: note('No contacts yet. Offer your number nearby, or type one in.')
        requests = [r for r in view['requests'] if comms_number(r.get('number'))]
        if requests:
            head('CONTACT REQUESTS')
            for r in requests:
                number,name = r['number'],clean(r.get('name'))
                rows.append(dict(text=f'{name}  {number} would like to be a contact',number=number,name=name,actions=[
                    ('Accept',lambda n=number:self.comms_act('accept',f'COMMS: accepting {n} as a contact.',number=n)),
                    ('Ignore',lambda n=number:self.comms_ignore(n)),
                    ('Block',lambda n=number,m=name:self.comms_block(n,m))]))
        blocked = [b for b in view.get('blocked',[]) if comms_number(b.get('number'))]
        if blocked:
            head('BLOCKED')
            for b in blocked:
                number,name = b['number'],clean(b.get('name'))
                rows.append(dict(text=f'{name}  {number}',number=number,name=name,actions=[('Unblock',lambda n=number:self.comms_unblock(n))]))
        head('NEARBY')
        nearby = self.comms_nearby()
        for ship,name,reach,number in nearby:
            where = 'docked here' if reach is None else f'{reach/1000:.1f} km'
            rows.append(dict(text=f'{name}{" "+number if number else ""}  {where}',actions=[('Offer number',lambda s=ship,m=name:self.comms_act(
                'offer',f'COMMS: your number offered to {m}.',ship=s))]))
        if not nearby: note('No pilots docked here or within 1.5 km.' if getattr(self,'presence',None) else 'Offline game: no other pilots.')
        return rows

    def comms_block(self, number, name):
        self.comms_act('block',f'COMMS: {number} blocked. They are not told.',number=number)

    def comms_unblock(self, number):
        self.comms_act('unblock',f'COMMS: {number} unblocked.',number=number)

    def comms_ignore(self, number):
        self.comms_act('ignore',f'COMMS: request from {number} ignored.',number=number)

    def comms_report(self, number, view):
        """Report a contact's latest message to the operator."""
        latest = next((m['id'] for m in reversed(view['messages']) if m.get('sender_number') == number and type(m.get('id')) is int),None)
        if latest is None:
            self.message = f'COMMS: nothing received from {number} to report.'
            return
        self.comms_act('report',f'COMMS: the latest message from {number} is reported to the operator.',message=latest)

    def comms_log_filtered(self, view):
        f = COMMS_FILTERS[self.comms_filter%len(COMMS_FILTERS)]
        keep = {'All':lambda m:True,'Ch16':lambda m:m.get('channel') == 'ch16','Direct':lambda m:m.get('channel') not in (None,'ch16'),
                'Distress+Urgency':lambda m:m.get('priority') in ('distress','urgency'),
                'Unread':lambda m:type(m.get('n')) is int and m['n'] >= self.comms_unread_after and not m.get('old'),
                'Contact':lambda m:self.comms_contact is not None and (m.get('sender_number') == self.comms_contact
                    or (m.get('sender_name') == 'YOU' and m.get('sender_number') is None and m.get('channel') == self.comms_contact))}[f]
        return [m for m in view['messages'] if keep(m)]

    def comms_calls(self, view):
        """Distress and urgency calls on the air (the DSC console's own alert is shown above them), newest first."""
        return [m for m in reversed(view['messages']) if m.get('priority') in ('distress','urgency')
                and not (m.get('sender_name') == 'DSC' and m.get('sender_number') is None)]   # a pilot called DSC has a number

    def acknowledge_selected_call(self):
        ship = self.disabled_ship
        if 'dsc' not in self.p.equipment or not ship or 'ident' not in ship:
            self.message = 'COMMS: no DSC alert to acknowledge. For pilot calls, fly to their system.'
            return
        self.acknowledge_distress()

    def draw_comms_page(self, view):
        d,dim = self.d,(135,175,185)
        self.buttons = []   # the page's buttons, handed to draw_mouse_ui (which starts the list afresh)
        if self.comms_tab not in self.comms_tabs(view): self.comms_set_tab(1)
        number = view['number'] if comms_number(view['number']) else ('offline' if getattr(self,'presence',None) is None else 'no number yet')
        d.text(35,64,'COMMS / '+COMMS_TABS[self.comms_tab][2:].upper(),GOLD)
        d.text(700,64,'YOUR NUMBER  '+number,GOLD)
        x = 35
        for n in self.comms_tabs(view):
            label = COMMS_TABS[n]
            w = len(label)*11+16
            self.mouse_button(x,92,w,label,action=lambda n=n:self.comms_set_tab(n))
            if n == self.comms_tab: d.rect(x,92,w,32,GOLD)
            x += w+8
        if view['errors'] and self.comms_tab != 1: d.text(35,615,str(view['errors'][-1])[:90],RED)
        hint = {1:'LEFT / RIGHT filter, C next contact, UP / DOWN select, R reports.',2:"UP/DOWN select; a button's first letter does it. N types a number.",
                3:'ENTER acknowledges the selected alert.'}.get(self.comms_tab,'')
        d.text(35,590,(hint+'  ' if hint else '')+'BACKSPACE returns.',dim)
        if self.comms_tab == 1: self.draw_comms_log(view); self.draw_comms_page_typing(view)
        elif self.comms_tab == 2: self.draw_comms_contacts(view)
        elif self.comms_tab == 3: self.draw_comms_distress(view)
        elif self.comms_tab == 4: d.text(45,160,'No missions yet. They come with the Trade Dog Licence.',GREEN)
        elif self.comms_tab == 5: d.text(45,160,'No information requests yet.',GREEN)
        elif self.comms_tab == 6: d.text(45,160,'No traffic.',GREEN)
        self.comms_page_buttons = list(self.buttons)

    def draw_comms_page_typing(self, view):
        """The Log tab's typing line (what is typed, or how to start; the channel and the priority) under the log, and
        in the bar below: Herbert's buttons while he can be called, then the quick replies."""
        d,y,x = self.d,615,35
        if view['errors']: d.text(x,y-25,str(view['errors'][-1])[:90],RED)   # over the hint: it matters more
        word = self.comms_priority_label()
        word_x = 1165-len('SÉCURITÉ')*11
        to = 'TO '+self.comms_channel_label()
        line_w = word_x-x-12
        if self.comms_typing_now(): self.text_cursor(x,y,'> '+self.comms_line[-(line_w//11-3):])
        else: self.page_row(x,y,line_w,to+'   ENTER types, P priority, TAB channel while typing',GREEN)
        d.text(word_x,y,word,RED if self.comms_priority in ('distress','urgency') else GOLD if self.comms_priority == 'safety' else (135,175,185))
        self.buttons.append((x,y,line_w,24,self.start_comms_typing))
        self.buttons.append((word_x-4,y,len(word)*11+8,24,self.cycle_comms_priority))
        self.comms_page_footer = ([(label,action) for _,label,action in self.herbert_actions()]
                                  +[(label,lambda text=text:self.quick_reply(text)) for label,text in COMMS_QUICK])   # draw_mouse_ui's bar

    def draw_comms_log(self, view):
        d = self.d
        x = 35
        for i,label in enumerate(COMMS_FILTERS):
            w = len(label)*11+16
            if label == 'Contact': label,w = self.comms_contact_label(view),len(self.comms_contact_label(view))*11+16
            self.mouse_button(x,138,w,label,action=lambda i=i:self.comms_set_filter(i,cycle=True))
            if i == self.comms_filter: d.rect(x,138,w,32,GOLD)
            x += w+8
        messages = self.comms_log_filtered(view)
        if messages: self.mouse_button(985,138,95,'Report',action=lambda:self.comms_report_selected(self.comms.view()))
        self.comms_log_select = max(0,min(self.comms_log_select,len(messages)-1))
        chosen = len(messages)-1-self.comms_log_select
        rows,first,last = [],0,0
        for i,message in enumerate(messages):
            color = self.comms_color(message)
            tag = '[CH16] ' if message.get('channel') == 'ch16' else '[DIRECT] '
            lines = self.comms_rows(message,COMMS_PAGE_WRAP-2-len(tag))
            lines = [('> ' if i == chosen and j == 0 else '  ')+(tag if j == 0 else '')+line for j,line in enumerate(lines)]
            if i == chosen: first,last = len(rows),len(rows)+len(lines)-1
            rows += [(row,GOLD if i == chosen else color) for row in lines]
        top,fit = 185,18
        end = len(rows)
        if first < end-fit: end = min(len(rows),max(last+1,first+fit))   # keep the selected message in view
        shown = rows[max(0,end-fit):end]
        if not shown: d.text(45,top,'No contacts yet.' if COMMS_FILTERS[self.comms_filter] == 'Contact' and not self.comms_contacts() else 'Nothing here yet.',(135,175,185))
        for i,(row,color) in enumerate(shown): d.text(45,top+i*22,row,color)

    def comms_set_filter(self, i, cycle=False):
        """Pick a Log filter. On Contact, picking it again (or C) moves to the next contact."""
        contacts = self.comms_contacts()
        if COMMS_FILTERS[i] == 'Contact':
            if contacts and (self.comms_contact not in contacts or (cycle and self.comms_filter == i)):
                at = contacts.index(self.comms_contact) if self.comms_contact in contacts and self.comms_filter == i else -1
                self.comms_contact = contacts[(at+1)%len(contacts)]
        self.comms_filter,self.comms_log_select = i,0

    def comms_contact_label(self, view):
        name = next((c.get('name') for c in view['contacts'] if c.get('number') == self.comms_contact),None)
        if COMMS_FILTERS[self.comms_filter] != 'Contact' or not self.comms_contact: return 'Contact'
        return 'Contact '+(''.join(ch for ch in name if ch.isprintable())[:16] if type(name) is str and name else self.comms_contact)

    def comms_report_selected(self, view):
        """Report the Log's selected message (any message from the server: direct or channel 16) to the operator."""
        messages = self.comms_log_filtered(view)
        if not messages: return
        message = messages[len(messages)-1-max(0,min(self.comms_log_select,len(messages)-1))]
        if type(message.get('id')) is not int:
            self.message = 'COMMS: this cannot be reported (only other pilots\' messages).'
            return
        self.comms_act('report','COMMS: message reported to the operator.',message=message['id'])

    def draw_comms_contacts(self, view):
        d,dim = self.d,(135,175,185)
        if self.comms_number_typing:
            d.text(45,142,'Type a number',GOLD)
            d.rect(210,138,180,32,GOLD)
            self.text_cursor(220,142,'RD-' if not self.comms_number_text else self.comms_number_text)
            d.text(410,142,'ENTER sends a request; BACKSPACE on empty cancels.',dim)
        else:
            self.mouse_button(35,138,170,'Type a number',action=self.start_number_typing)
            d.text(220,142,'N types a number and sends a contact request.',dim)
        rows = self.comms_contact_rows(view)
        selectable = [i for i,row in enumerate(rows) if row['actions']]
        if selectable: self.comms_select %= len(selectable)
        chosen = selectable[self.comms_select] if selectable else None
        fit = 8   # the rest of the page is the chosen contact's name history
        start = max(0,min((chosen or 0)-fit+2,len(rows)-fit))
        for line,i in enumerate(range(start,min(len(rows),start+fit))):
            row,y = rows[i],185+line*36
            if row.get('head'):
                d.text(45,y+4,row['text'],GOLD); continue
            if not row['actions']:
                d.text(60,y+4,row['text'],dim); continue
            d.text(45,y+4,('> ' if i == chosen else '  ')+row['text'][:52],GOLD if i == chosen else GREEN)
            x = 650
            for label,action in row['actions']:
                w = len(label)*11+16
                self.mouse_button(x,y,w,label,action=lambda a=action,s=selectable.index(i):(setattr(self,'comms_select',s),a()))
                x += w+8
        number = rows[chosen].get('number') if chosen is not None else None
        if number:
            d.text(45,482,f'{rows[chosen]["name"]}  {number}',CREAM)
            for i,(text,color) in enumerate(self.history_lines(number,3,rows[chosen]['name'])): d.text(60,508+i*22,text,color)

    def draw_comms_distress(self, view):
        d,dim,ship = self.d,(135,175,185),self.disabled_ship
        y = 145
        if 'dsc' not in self.p.equipment:
            d.text(45,y,'No DSC comms console fitted. Outfitting sells one at mech level 3+.',GOLD)
        elif not ship or 'ident' not in ship:
            d.text(45,y,'No DSC alerts yet. It listens while you fly.',GREEN)
        else:
            reach,bearing = self.distress_bearing(ship['object'])
            ago = max(0,time.time()-ship['sent'])
            left = max(0,ship['lost_at']-time.time())
            rows = [('Identity',ship['ident']),('Nature of distress',ship['nature'].upper()),
                    ('Position',f'{reach/1000:.2f} km, bearing {bearing:03d} (clockwise from your nose)'),
                    ('First alert',f'{ago/60:.0f} min ago'),('Crew estimate',f'about {math.ceil(left/60)} min of survival left' if left else 'critical'),
                    ('Status','ACKNOWLEDGED by you' if ship['acknowledged'] else 'UNACKNOWLEDGED: repeating every minute')]
            d.text(35,y,'>',GOLD)
            for i,(label,value) in enumerate(rows):
                d.text(55,y+i*30,f'{label:<20}',dim); d.text(330,y+i*30,value,RED if label == 'Nature of distress' else GREEN)
            y += len(rows)*30
            if not ship['acknowledged']: self.mouse_button(45,y,190,'Acknowledge',action=self.acknowledge_selected_call)
            d.text(250,y+4,'ENTER acknowledges and tracks. Fly there; N hails.',GOLD)
            y += 40
        d.text(45,y+10,'CALLS ON THE AIR (distress and urgency)',GOLD)
        calls = self.comms_calls(view)
        if not calls: d.text(45,y+40,'None heard.',dim)
        rows = []
        for message in calls[:8]: rows += [(row,RED) for row in self.comms_rows(message,COMMS_PAGE_WRAP)]
        for i,(row,color) in enumerate(rows[:max(0,(575-(y+40))//22)]): d.text(45,y+40+i*22,row,color)

    def draw_comms_strip(self, items, right, x=28, y=STRIP_Y):
        """Direct, distress and urgency messages from the last few seconds, newest first, on one line."""
        for message in reversed(items):
            sender = message.get('sender_name') if type(message.get('sender_name')) is str else ''
            number = message.get('sender_number')
            sender = (sender or '?')+(' '+number if comms_number(number) else '')   # Name RD-xxxx, as the log shows it
            text = message.get('text') if type(message.get('text')) is str else ''
            line = ''.join(c if c.isprintable() else ' ' for c in f'{sender}: {text}')[:60]
            room = (right-x)//TICKER_CHAR
            if room < 12: break
            line = line[:room]
            self.d.text(x,y,line,self.comms_color(message))
            x += (len(line)+3)*TICKER_CHAR

    def toggle_feedback(self):
        """Ctrl+0: the bug and suggestion screen from anywhere (again goes back)."""
        if self.mode == 'feedback': self.mode = self.feedback_return; return
        if self.mode in HOLD_SCREENS or self.mode == 'menu': return
        self.alert = None
        self.feedback_return,self.mode = self.mode,'feedback'
        self.release_mouse(); self.keys.clear()
        self.swallow_text = '0'   # some keyboards also type the 0

    def key_hint(self, legacy):
        """The keyboard key that does what an on-screen button's action key does, for its label."""
        if legacy is None: return None   # a button with no key (its retired-key entries are None too)
        screens = {ord('g'): '1', ord('x'): '2', ord('9'): '3', ord('8'): '8', ord('1'): '9', ord('0'): 'Ctrl+0'}
        letters = SCREEN_LETTERS.get(self.mode, {})
        for new, old in letters.items():
            if old == legacy: return 'Tab' if new == TAB else chr(new).upper()
        if self.mode in ('flight','cruise'):
            if ord('a') <= legacy <= ord('z') and legacy not in letters and legacy not in RETIRED: return chr(legacy).upper()
            for new, old in FLIGHT_CTRL.items():
                if old == legacy: return 'Ctrl+'+chr(new).upper()
            if legacy == TAB: return '5'
        if self.mode == 'money' and legacy in (ord('1'),ord('2'),ord('3'),ord('4'),ord('5'),ord('6')): return None
        if legacy in screens: return screens[legacy]
        if legacy == ord('3'): return 'Ctrl+M'
        return None

    def key(self, k):
        # Escape is a global emergency save-and-close, even inside text fields. An open story window takes it first.
        if k == 27 and getattr(self,'story',None):
            self.close_story()
            return
        if k == 27:
            self.request_exit()
            return
        if self.inbox_blocks_input(): return
        if self.mode == 'bank' and self.bank_custom is not None:
            # Typing an amount: digits arrive as text input, so shortcut keys are paused.
            if k == 8: self.bank_custom = self.bank_custom[:-1]
            elif k == 13: self.set_custom_bank_amount()
            return
        # Backspace is Back on every screen; in a text field it still deletes.
        if k == 8 and not self.active_text_field() and not (self.mode == 'map' and self.map_input) and self.mode not in ('market','flight','cruise','hyperspace','dead','prison'):
            self.mouse_back()
            return
        if k == 8 and self.text_selection_all and self.text_selection_mode == self.mode and self.active_text_field():
            owner,name,_ = self.active_text_field()
            setattr(owner,name,'')
            self.text_selection_all = False
            return
        if self.mode == 'menu':
            if k in (27,96): self.mode = self.menu_return
            elif k in (UP,DOWN,LEFT,RIGHT):
                self.menu_selected = (self.menu_selected+(-1 if k in (UP,LEFT) else 1))%len(self.menu_actions())
            elif k == 13: self.choose_menu_action(self.menu_selected)
            return
        if k == 96 and self.mode not in ('feedback','notes','redeem','rename','choose_name','registry') and not (self.mode == 'map' and self.map_input):
            self.menu_return,self.mode = self.mode,'menu'
            self.release_mouse()
            self.keys.clear()
            self.alert = None
            return
        if self.mode == 'notes':
            if k == UP: self.notes_scroll += 5
            elif k == DOWN: self.notes_scroll = max(0,self.notes_scroll-5)
            elif k == 27: self.mode = self.notes_return; self.checkpoint()
            elif k == 8: self.p.notes = self.p.notes[:-1]
            elif k == 13: self.text_input('\n')
            return
        if self.mode == 'reports':
            if k in (LEFT,ord('a')): self.report_period = (self.report_period-1)%3
            elif k in (RIGHT,ord('d')): self.report_period = (self.report_period+1)%3
            return
        if self.mode == 'trades':
            pages = max(1,math.ceil(len(self.p.trade_log)/14))
            if k == UP: self.trades_page = min(pages-1,self.trades_page+1)
            elif k == DOWN: self.trades_page = max(0,self.trades_page-1)
            return
        if self.mode == 'hail':
            if k in (ord('1'),ord('2'),ord('3')): self.hail_ask(HAIL_ASKS[k-ord('1')])
            elif k == ord('4') and self.hail['counter']: self.hail_settle(self.hail['counter'])
            elif k == ord('5'): self.hail_cargo()
            return
        if self.mode == 'intro':
            naming = self.intro_page == 0 and not self.intro_online()
            if k == 8 and naming: self.p.name = self.p.name[:-1]
            elif k in (13,RIGHT) or (k == 32 and not naming): self.intro_next()
            elif k == LEFT: self.intro_page = max(0,self.intro_page-1)
            return
        if self.mode == 'prison':
            if k == ord('w'): self.prison_work()
            elif k == ord('b'): self.prison_bribe()
            return
        if self.mode == 'rename':
            if k == 8: self.p.name = self.p.name[:-1]
            elif k == 13: self.finish_rename()
            return
        if self.mode == 'choose_name':
            if k == 8: self.choose_name_text = self.choose_name_text[:-1]
            elif k == 13: self.finish_choose_name()
            return
        if self.mode == 'registry':
            if k == 8 and self.registry_text: self.registry_text = self.registry_text[:-1]
            elif k == 8: self.mouse_back()   # an empty field: Backspace is Back, to the VMS
            elif k == 13: self.submit_registry()
            return
        if self.mode == 'redeem':
            owner,name,_ = self.active_text_field()
            if k == 27: self.mode = 'money'
            elif k == TAB:
                self.pay_field = 'amount' if self.pay_field == 'code' else 'code'
                self.text_selection_all = False
            elif k == 8: setattr(owner,name,getattr(owner,name)[:-1])
            elif k == 13: self.submit_payment_field()
            return
        if k == ord('-') and self.mode != 'feedback' and not (self.mode == 'map' and self.map_input):
            self.notes_return,self.mode = self.mode,'notes'
            self.alert = None
            self.release_mouse()
            self.keys.clear()
            return
        if k == ord('x') and self.mode != 'feedback' and not (self.mode == 'map' and self.map_input):
            self.open_hub('vms')
            return
        if k == ord('g') and self.mode in ('money','vms'):
            self.open_navigation()
            return
        if self.mode == 'vms':
            if k == 27: self.mode = self.vms_return
            elif k == ord('9'): self.open_hub('money')
            elif k == ord('8'):
                self.engineering_return,self.mode = 'vms','engineering'
            elif k == ord('d'): self.mode = 'licence'; self.keys.clear()
            elif k == ord('n'): self.open_registry()
            elif k in (ord('f'),ord('k'),ord('r'),ord('u'),ord('l')):
                if self.vms_return != 'market': self.message = 'Dock first.'
                elif k == ord('f'): self.message = self.p.refuel(); self.checkpoint()
                elif k == ord('k'): self.message = self.p.sell_fuel(); self.checkpoint()
                elif k == ord('r'): self.message = self.p.repair(); self.checkpoint()
                elif k == ord('u'): self.outfit_return,self.mode = 'vms','outfit'
                elif k == ord('l'): self.mode = 'market'; self.request_launch()
            return
        if self.mode == 'licence':
            if k == ord('d'): self.mode = 'vms'   # Backspace (Back) too; Esc saves and closes, as everywhere
            elif k == ord('b'): self.licence_book()
            elif k in (ord('s'),ord('c')): self.toggle_public({ord('s'):'skills',ord('c'):'check'}[k])
            elif k == ord('a') and self.licence_lessons(): self.ask_herbert_lesson(self.licence_lessons()[0])
            return
        if self.mode == 'money':
            if k in (27,ord('9')): self.mode = self.money_return
            elif k == ord('6'): self.trades_page,self.mode = 0,'trades'
            elif k == ord('e'): self.mode = 'reports'
            elif self.money_return != 'market' and k != ord('0'): self.message = 'Dock first.'
            elif k == ord('1'): self.mode = 'bank'
            elif k == ord('2'):
                if self.exchange_available(): self.mode = 'exchange'
                else: self.message = 'Dock to use the Crymto exchange.'
            elif k == ord('3'): self.mode = 'redeem'
            elif k == ord('4'): self.pay_fines()
            elif k in (ord('5'),ord('j')): self.mode = 'jobs'; self.alert = None
            elif k == ord('0'): self.feedback_return,self.mode = 'money','feedback'
            return
        if (k == ord('9') and self.mode != 'feedback' and not (self.mode == 'map' and self.map_input)) or (k == ord('p') and self.mode in ('market','outfit')):
            self.open_hub('money')
            return
        if self.mode == 'trade_deal' and k != ord('0'):
            if k == ord('y'):
                self.message = self.market_trade(self.deal_good,False,clean_deal=True)
                self.mode = 'market'
                self.checkpoint()
            elif k in (27,ord('n')): self.mode = 'market'
            return
        if self.mode == 'exchange' and k != ord('0'):
            if k in (27,ord('e')): self.mode = 'money'
            elif k == ord('l'): self.convert_crymto(True)
            elif k == ord('b'): self.convert_crymto(False)
            return
        if k == ord('c') and self.mode == 'market':
            if self.selected not in ILLEGAL: self.message = 'Crymto buys contraband only.'
            else: self.message = self.market_trade(self.selected,True,use_crymto=True); self.checkpoint()
            return
        if k == ord('n') and self.mode == 'market':
            if self.selected not in ILLEGAL or self.p.cargo[self.selected] < 1:
                self.message = 'Select contraband aboard to sell for clean credits.'
            else:
                self.deal_good,self.mode = self.selected,'trade_deal'
                self.alert = None
            return
        if k == ord('e') and self.mode in ('market','outfit','bank'):
            if self.exchange_available(): self.mode = 'exchange'; self.alert = None
            else: self.message = 'Dock to use the Crymto exchange.'
            return
        if self.mode == 'feedback':
            if k in (27,ord('0')):
                if k == 27: self.mode = self.feedback_return
            elif k == 8: self.feedback_text = self.feedback_text[:-1]
            elif k == 13: self.text_input('\n')
            return
        if k == ord('0') and not (self.mode == 'map' and self.map_input):
            self.feedback_return,self.mode = self.mode,'feedback'
            self.release_mouse()
            self.keys.clear()
            self.alert = None
            return
        if self.mode == 'planet_profile':
            if k in (27,ord('i'),ord('g')): self.mode = 'map'
            elif k in (LEFT,RIGHT): self.profile_system = (self.profile_system+(-1 if k == LEFT else 1))%len(SYSTEMS)
            return
        if self.mode == 'jobs':
            if self.p.dock_job is None and k in (UP,DOWN):
                self.job_selected = (self.job_selected+(-1 if k == UP else 1))%3
            elif self.p.dock_job is None and k == 13: self.start_job(self.job_selected)
            elif k in (27,ord('j')): self.mode = 'money'; self.checkpoint()
            elif k in (ord('1'),ord('2'),ord('3')):
                choice = k-ord('1')
                if self.p.dock_job is None: self.start_job(choice)
                else: self.answer_job(choice)
            return
        if k == ord('j') and self.mode in ('market','outfit','bank'):
            self.mode = 'jobs'
            self.alert = None
            return
        if self.mode == 'bank':
            if k in (ord('9'),27): self.mode = 'money'
            elif k == UP: self.selected = (self.selected-1)%len(GOODS)
            elif k == DOWN: self.selected = (self.selected+1)%len(GOODS)
            elif k == ord('d'): self.bank_transfer(True)
            elif k == ord('w'): self.bank_transfer(False)
            elif k == ord('b'): self.buy_storage(False)
            elif k == ord('r'): self.buy_storage(True)
            elif k == ord('s'): self.transfer_storage(True)
            elif k == ord('t'): self.transfer_storage(False)
            return
        if k == ord('9') and self.mode in ('market','outfit'):
            self.mode = 'bank'
            self.alert = None
            return
        if self.mode == 'departure':
            if k == 27: self.mode = 'market'
            elif k == ord('l') and self.departure_remaining <= 0: self.launch()
            return
        if self.mode == 'engineering':
            if k in (ord('8'),27): self.mode = self.engineering_return
            elif k == ord('t'): self.train_engineering()
            elif k == ord('r'): self.attempt_engineering()
            elif k == ord('h'): self.attempt_engineering(True)
            return
        if k == ord('8') and self.mode in ('flight','market','outfit'):
            self.engineering_return = self.mode
            self.mode = 'engineering'
            self.keys.clear()
            return
        if self.mode == 'launch_warning':
            if k == ord('g'):
                self.map_return,self.mode = self.launch_return,'map'
                return
            if k == ord('l'): self.request_departure()
            elif k == ord('f'):
                self.message = self.p.refuel()
                self.save()
                if not self.launch_warnings(): self.mode = self.launch_return
            elif k == 27: self.mode = self.launch_return
            return
        if self.mode == 'distress':
            if k in (UP,DOWN):
                self.rescue['selected'] = (self.rescue['selected']+(-1 if k == UP else 1))%len(self.rescue['offers'])
            elif k == ord('n'): self.negotiate_rescue()
            elif k == ord('a'): self.accept_rescue()
            elif k in (ord('r'),27):
                self.rescue = None
                self.mode = 'flight'
                self.keys.clear()
                self.message = 'Recovery declined. Nothing paid.'
            return
        if k == ord('6') and self.mode in ('flight','cruise'):
            self.open_distress()
            return
        if self.mode == 'hyperspace' and k not in (27,ord('3')): return
        if self.mode == 'map' and self.map_input:
            self.map_edit(k)
            return
        if k == ord('2'):  # Update screen
            if self.mode == 'updates': self.mode = self.update_return
            else:
                self.update_return = self.mode
                self.mode = 'updates'
            self.keys.clear()
            return
        if self.mode == 'updates':
            if k == 27: self.mode = self.update_return
            return
        if k == ord('3'):
            self.d.is_fullscreen = not self.d.is_fullscreen
            self.d.fullscreen(self.d.win, 0x1001 if self.d.is_fullscreen else 0)
            return
        if k == 27:
            self.request_exit()
            return
        if self.mode == 'dead':
            if k == ord('r'):
                self.recover_destroyed_pilot()
                return
            if k == ord('n'):
                self.p = Pilot()
                self.tutor.intro_closed()   # the new commander gets Herbert's call again
                self.shield = 100
                self.mode = 'market'
                self.save()
            return
        if k == ord('1'):
            if self.mode == 'help': self.mode = self.help_return
            else:
                self.help_return = self.mode
                self.mode = 'help'
            self.keys.clear()
            return
        if self.mode == 'help':
            if k == 13: self.mode = self.help_return
            elif k in (LEFT,RIGHT): self.help_page=(self.help_page+(-1 if k == LEFT else 1))%len(self.help_sections())
            return
        if k == ord('g'):
            if self.mode == 'map': self.mode = self.map_return
            else:
                self.map_return = self.mode
                self.mode = 'map'
                if self.p.waypoint:
                    self.map_cursor = self.p.waypoint['position'][:]
                    self.cursor_mode = self.p.waypoint['system'] is None
                    if not self.cursor_mode: self.target = self.p.waypoint['system']
                else: self.map_cursor = coordinates(self.target)
            self.keys.clear()
            return
        if self.mode == 'map':
            if k == ord('i'):
                system = self.selected_waypoint()['system']
                if system is None: self.message = 'No planet here. Select a named planet.'
                else: self.profile_system,self.mode = system,'planet_profile'
            elif k == ord('/'):

                self.map_input,self.map_text = 'search',''
            elif k == ord('c'):
                self.map_input,self.map_text = 'coordinates',''
            elif k == 9:
                self.cursor_mode = not self.cursor_mode
            elif k in (LEFT,RIGHT,UP,DOWN):
                if self.cursor_mode:
                    axis = 0 if k in (LEFT,RIGHT) else 1
                    step = -.1 if k in (LEFT,UP) else .1
                    self.map_cursor[axis] = round(max(0,min(10,self.map_cursor[axis]+step)),2)
                else:
                    self.target = (self.target + (-1 if k in (LEFT,UP) else 1))%8
                    self.map_cursor = coordinates(self.target)
            elif k == 13: self.lock_waypoint()
            elif k == ord('h'):
                self.lock_waypoint()
                self.jump()
            elif k == ord('t'):
                self.lock_waypoint()
                self.begin_cruise()
            return
        if self.mode in ('market', 'outfit'):
            if k == ord('u'):
                if self.mode == 'outfit': self.mode = self.outfit_return
                else: self.outfit_return,self.mode = 'market','outfit'
                return
            if k == ord('l'): self.request_launch(); return
            if k == ord('f'):
                self.message = self.p.refuel()
                self.save()
            if k == ord('p'):
                if self.p.funds() >= self.p.fine:
                    self.p.spend(self.p.fine,'Fines')
                    self.p.book('fines',-self.p.fine)
                    self.p.fine = 0
                    self.message = 'Fines cleared.'
                    self.save()
                else: self.message = f'Outstanding fine: {self.p.fine} cr.'
            if k == ord('r'):
                self.message = self.p.repair()
                self.save()
            if self.mode == 'outfit':
                if k == UP: self.shop_selected = (self.shop_selected-1)%len(EQUIPMENT)
                if k == DOWN: self.shop_selected = (self.shop_selected+1)%len(EQUIPMENT)
                if k in (ord('b'),13):
                    self.message = self.p.buy_equipment(self.shop_selected)
                    self.save()
                if k == ord('s'):
                    self.message = self.p.sell_equipment(self.shop_selected)
                    self.save()
            else:
                if k == UP: self.selected = (self.selected-1)%len(GOODS)
                if k == DOWN: self.selected = (self.selected+1)%len(GOODS)
                if k in (ord('b'),ord('s')):
                    self.message = self.market_trade(self.selected,k==ord('b'))
                    self.save()
            return
        if self.mode == 'cruise':
            if k == ord('t'):
                self.arrive(self.p.position, None)
                self.message = 'Cruise cancelled.'
            return
        if self.mode != 'flight': return
        if k == ord('n') and self.mode == 'flight':
            self.hail_disabled_ship()
            return
        if k == ord('7'):
            # Your own call when docking means arrest is your choice to surrender: then D may take you in.
            if not self.p.deep_space and self.arrest_pending(): self.autopilot_consent = True
            self.request_docking()
            return
        if k == ord('4'):
            self.rear_view = not self.rear_view
            self.laser_flash = 0
            self.message = (f'REAR VIEW - rear {LASER_NAMES[self.p.rear_laser].lower()} ready. V changes it.' if 'rear' in self.p.equipment else 'REAR VIEW - no rear laser fitted (outfitting).') if self.rear_view else 'FORWARD VIEW.'
            if self.rear_view: self.licence_view('rear')
            return
        if k == ord('5'):
            targets = ([self.enemy] if self.enemy is not None else [])+([self.disabled_ship['object']] if self.disabled_ship else [])+[t['object'] for t in self.traffic]+[p['object'] for p in self.other_players.values()]
            current = next((i for i,target in enumerate(targets) if target is self.ship_target),-1)
            self.ship_target = targets[current+1] if current+1 < len(targets) else None
            self.message = 'Ship target selected.' if self.ship_target else 'No ship selected.'
            if self.ship_target: self.licence_view('target')
            return
        if k == ord('h'):
            self.jump()
            return
        if k == ord('t'): self.begin_cruise()
        if k == ord('b'):
            if self.p.mines:
                self.p.mines -= 1
                self.cloaked = False
                self.cancel_surrender('mine deployed.')
                self.mine_objects.append([0.,0.,-40.,1.5,75.,'player'])
                self.message = 'Mine laid. Arms in 1.5s. Keep clear!'
            else: self.message = 'No mines aboard (outfitting).'
        if k == ord('z'):
            if 'jammer' not in self.p.equipment: self.message = 'Signal jammer not fitted.'
            elif self.jammer_cooldown > 0: self.message = f'Jammer cooling down: {self.jammer_cooldown:.0f}s.'
            elif self.p.fuel < .05: self.message = 'Insufficient fuel for jammer.'
            else:
                self.p.fuel -= .05
                self.jamming,self.jammer_cooldown = 8,20
                self.message = 'Jamming active for 8 seconds.'
        if k == ord('k'):
            if 'cloak' not in self.p.equipment: self.message = 'Phase cloak not fitted.'
            elif self.p.fuel <= 0: self.message = 'Insufficient fuel for cloaking.'
            else:
                self.cloaked = not self.cloaked
                self.message = 'Cloak engaged.' if self.cloaked else 'Cloak disengaged.'
        if k == ord('i'):
            self.fine_control = not self.fine_control
            self.message = 'Fine steering ON: arrows and roll at 20%.' if self.fine_control else 'Normal steering.'
        if k == ord('y') and not self.course_assist and self.guidance_down():
            self.message = GUIDANCE_DOWN[self.guidance_down()]
        elif k == ord('y'):
            self.course_assist = not self.course_assist
            self.guidance_fresh = self.course_assist   # the first update refuses a target behind, the station too
            self.autodock = False
            if self.course_assist:
                self.message = 'Approach guidance ON. You set throttle and roll; request clearance.'
            else: self.message = 'Approach guidance OFF.'
        if k == ord('p'):
            self.nav = 'planet'
        if k in (UP, DOWN, LEFT, RIGHT, ord('w'),ord('s'),ord('q'),ord('e')):
            # The pilot always wins: the ship keeps the speed and heading the Autopilot left it with.
            if self.autodock or self.autopilot_armed: self.message = 'Manual control.'
            self.autodock = self.autopilot_armed = False
            if k in (UP,DOWN,LEFT,RIGHT): self.course_assist = False
        if k == ord('d'):
            if self.p.deep_space:
                self.message = 'No station here. Lock a planet in Nav (1).'
                return
            self.nav = 'station'
            self.message = 'Slot: centre +/-14m, height +/-6m, roll +/-14deg, speed 1-25.'
        if k == ord('c'): self.autopilot_key()
        if k == ord('v'):
            # Each laser you own sits on one mount at a time; the basic burst laser is fitted to both.
            p = self.p
            if self.rear_view:
                if 'rear' not in p.equipment:
                    self.message = 'No rear laser fitted (outfitting).'
                    return
                available = [name for name in LASERS if name == 'pulse' or (name in p.equipment and name != p.laser)]
                p.rear_laser = available[(available.index(p.rear_laser)+1)%len(available)] if p.rear_laser in available else 'pulse'
                self.message = 'Rear mount: '+LASER_NAMES[p.rear_laser]+'.'
                return
            available = [name for name in LASERS if name == 'pulse' or (name in p.equipment and not (name == p.rear_laser and 'rear' in p.equipment))]
            p.laser = available[(available.index(p.laser)+1)%len(available)] if p.laser in available else 'pulse'
            self.message = LASER_NAMES[p.laser] + ' selected.'
        if k == ord('m'):
            if not self.enemy: self.message = 'No hostile target.'
            elif not self.p.missiles: self.message = 'No missiles (outfitting).'
            else:
                self.cloaked = False
                self.cancel_surrender('missile fired.')
                self.p.missiles -= 1
                self.missiles_in_flight.append(dict(position=[0.,-25.,40.]))
                self.message = 'Missile away! Tracking target.'
        if k == ord('a'):
            self.nav = 'asteroid'
            self.message = 'Asteroids selected. V laser, SPACE fire, O scoop.'
        if k == ord('j'):
            self.nav = 'sun'
            self.message = f'Sun beacon. With an ECS: skim below {SCOOP_ALTITUDE} m altitude at speed {SCOOP_SPEEDS[0]}-{SCOOP_SPEEDS[1]}; watch heat!'
        if k == ord('o'): self.scoop()

    def selected_waypoint(self):
        position = self.map_cursor[:] if self.cursor_mode else coordinates(self.target)
        closest = min(range(8),key=lambda i: galactic_distance(position,coordinates(i)))
        system = closest if galactic_distance(position,coordinates(closest)) < .12 else None
        if system is not None: position = coordinates(system)
        return dict(name=SYSTEMS[system][0] if system is not None else 'Deep-space waypoint',position=position,system=system)

    def lock_waypoint(self):
        self.p.waypoint = self.selected_waypoint()
        w = self.p.waypoint
        self.nav = 'course'
        self.message = f'Course locked: {w["name"]} ({w["position"][0]:.2f}, {w["position"][1]:.2f}).'
        self.herbert_event('course')
        if self.mode in ('market','outfit') or (self.mode == 'map' and self.map_return in ('market','outfit')): self.save()

    def map_edit(self, key):
        if key == 27:
            self.map_input = None
            return
        if key == 8: self.map_text = self.map_text[:-1]
        elif key == 13:
            if self.map_input == 'search':
                matches = [i for i,s in enumerate(SYSTEMS) if self.map_text.casefold() in s[0].casefold()]
                if not self.map_text or not matches:
                    self.message = 'No matching planet. Try another name.'
                    return
                self.target = matches[0]
                self.map_cursor = coordinates(self.target)
                self.cursor_mode = False
            else:
                try: position = [float(n) for n in self.map_text.replace(',',' ').split()]
                except ValueError: position = []
                if not valid_coordinates(position):
                    self.message = 'Enter X,Y from 0 to 10, e.g. 4.5,6.2.'
                    return
                self.map_cursor = position
                self.cursor_mode = True
            self.map_input = None
            self.lock_waypoint()
        elif 32 <= key <= 126 and len(self.map_text) < 40:
            self.map_text += chr(key)

    def autopilot_key(self):
        """C: the Autopilot on, anywhere in a system, or off again."""
        if self.autodock or self.autopilot_armed:
            self.autodock = self.autopilot_armed = False
            self.message = 'Manual control.'
            return
        if self.check_flight: self.message = CHECK_FLIGHT_MANUAL; return   # her test is of the pilot
        if self.p.deep_space: self.message = 'No station in deep space.'; return
        if 'docking' not in self.p.equipment: self.message = 'Buy an autopilot in outfitting (U).'; return
        if self.broken_down: self.message = 'Drive disabled. Engineering 8 or distress Ctrl+E.'; return
        if self.enemy and not getattr(self,'pirate_held',False): self.message = 'Autopilot unavailable: under attack.'; return
        if self.jump_charge:
            self.autopilot_armed = True
            self.message = 'Autopilot armed: takes over on arrival.'
            return
        _,port,(_,_,z) = self.docking_port()
        distance = math.sqrt(sum(v*v for v in port['position']))
        if distance <= AUTOPILOT_HANDOVER:   # today's checks, unchanged in meaning
            if z <= 65 and stations.approach_angle(port) > stations.APPROACH_CONE:
                self.message = 'Autopilot: line up with a port first (within 30°).'; return
            if z <= 65: self.message = 'Autopilot: too close to the port. Back off.'; return
            if not self.docking_permitted(): self.message = 'Docking refused: wanted status.'; return
            if not self.autopilot_permitted():
                self.message = 'Autopilot: '+self.AUTOPILOT_HOLD_TEXT.get(self.autopilot_hold_reason(),'docking refused.'); return
        needed = distance*THRUST_FUEL_PER_METRE*self.p.mass_factor
        if needed > self.p.fuel:
            self.message = f'Autopilot: not enough fuel to reach the station ({litres(needed)} needed, {litres(self.p.fuel)} aboard).'
            return
        self.autopilot_engage()
        if not self.dock_clearance and distance <= AUTOPILOT_CLEARANCE_RANGE and self.autopilot_permitted(): self.request_docking()
        self.message = 'Autopilot engaged. D or manual controls cancel.'

    def autopilot_engage(self):
        self.course_assist = False
        self.autodock = True
        self.autopilot_armed = False
        self.autopilot_said = None
        self.autopilot_request_in = 0.
        self.nav = 'station'

    def autopilot_jump_cancelled(self):
        """The jump is off: an Autopilot armed for it carries on here."""
        if not self.autopilot_armed: return
        self.autopilot_armed = False
        self.autopilot_engage()
        self.message += ' Autopilot back on.'

    def autopilot_permitted(self):
        """Whether the Autopilot may radio and dock here by itself: the station lets you dock freely, or you have
        chosen to surrender (surrendering, or you radioed with R yourself and hold the clearance to surrender). It never
        takes a wanted pilot in to be arrested, or settles a fine for you: checked every tick, so a fine that arrives
        mid-approach stops it short. A hostile station that has lost its police lets anyone dock, but radioing it
        means surrender or a settled fine (request_docking), so that too is the pilot's own R."""
        return (self.surrendering or (self.autopilot_consent and self.dock_clearance > 0)
                or (self.station_allows() and not self.arrest_pending() and not self.station_hostilities[self.p.system]))

    def autopilot_hold_reason(self):
        """Why it may not dock: 'arrest' (a lawful station would arrest you), 'hostile' (a hostile station without
        police: docking means surrender or settlement) or 'refused'."""
        if self.arrest_pending(): return 'arrest'
        if self.station_hostilities[self.p.system] and self.station_allows(): return 'hostile'
        return 'refused'

    AUTOPILOT_HOLD_TEXT = dict(arrest='docking here means arrest. R to surrender, then D.',
                               hostile='station hostile. Docking means surrender or settlement (R).')

    def autopilot_hold(self, where='at the approach point'):
        """Stopped short of the station, refused: say why, once. Facing arrest or a hostile station's terms it hands
        back once stopped outside the security zone (autopilot_backed_off), so R then D brings it back."""
        reason = self.autopilot_hold_reason()
        if self.autopilot_said != reason:
            self.autopilot_said = reason
            self.message = (f'Autopilot holding {where}: {self.AUTOPILOT_HOLD_TEXT[reason]}' if reason in self.AUTOPILOT_HOLD_TEXT
                            else f'Autopilot holding {where}. Docking refused: hostile or wanted status.')
        if reason != 'refused' and abs(self.speed) < .5 and self.autopilot_backed_off():
            self.autodock,self.speed = False,0.   # stopped dead: no creep into the port

    def autopilot_backed_off(self):
        """True unless it sits in front of the port inside AUTOPILOT_HOLD_OFF, where a stopped ship without
        clearance would set off the station's security check."""
        _,_,(x,y,z) = self.docking_port()
        return not (-100 < z < AUTOPILOT_HOLD_OFF and math.hypot(x,y) < 250)

    def autopilot_far(self):
        """True while it flies to the approach point; False once today's approach flies the last 2.5 km. Refused
        docking, it holds at the approach point (and a little inside it)."""
        _,port,_ = self.docking_port()
        distance = math.sqrt(sum(v*v for v in port['position']))
        return distance > AUTOPILOT_HANDOVER or (distance > AUTOPILOT_HANDOVER-300 and not self.autopilot_permitted())

    def autopilot_stage(self):
        """'to station', 'lining up' or 'docking', or '' when it is off."""
        if not self.autodock or self.mode != 'flight' or self.p.deep_space: return ''
        if self.autopilot_far(): return 'to station'
        return 'docking' if stations.approach_angle(self.docking_port()[1]) <= AUTODOCK_CONE else 'lining up'

    def autopilot_status(self):
        """The cockpit's AUTOPILOT line, or '' when it is off."""
        stage = self.autopilot_stage()
        if not stage: return ''
        if self.autopilot_said in ('refused','arrest','hostile'): return 'AUTOPILOT: holding, '+self.autopilot_said
        if stage == 'to station':
            distance = math.sqrt(sum(v*v for v in self.docking_port()[1]['position']))
            return f'AUTOPILOT: to station {distance/1000:.1f} km'
        return 'AUTOPILOT: '+stage

    def autopilot_turn(self, look, dt, mass):
        """Turn the nose towards look with the player's own turning path (as approach guidance does); the yaw
        and pitch errors."""
        lx,ly,lz = look
        c,s = math.cos(self.roll),math.sin(self.roll)
        lx,ly = lx*c+ly*s,-lx*s+ly*c
        turn = self.handling()
        yaw_error,pitch_error = math.atan2(lx,lz),math.atan2(ly,math.hypot(lx,lz))
        if not self.broken_down and self.p.fuel > 0:
            self.turn_world(max(-.65*dt/mass*turn,min(.65*dt/mass*turn,yaw_error)),max(-.5*dt/mass*turn,min(.5*dt/mass*turn,pitch_error)))
        return yaw_error,pitch_error

    def autopilot_obstacles(self):
        """(centre, keep-out radius) for everything it steers round: the station's body, the planet (beyond the
        slingshot's reach), other ships and rocks. Only beyond the 2,500 m handover, by design: inside it today's
        approach logic flies unchanged, and it does not steer round ships."""
        middle = [c+a*stations.LENGTH/2 for c,a in zip(self.station,self.station_axis)]
        found = [(middle,stations._bound(self.station_kind())+150),(self.planet,self.planet_radius*3+100)]
        ships = [t['object'] for t in self.traffic]+[p['object'] for p in self.other_players.values()]
        if self.disabled_ship: ships.append(self.disabled_ship['object'])
        found += [(obj[:3],AUTOPILOT_SHIP_CLEARANCE) for obj in ships+self.asteroids]
        return found

    def autopilot_avoid(self, target):
        """Where to aim for target: target itself, or, when the straight line passes through a keep-out sphere, a
        point beside the nearest such sphere (half as far out again) on the side the line passes."""
        length2 = sum(v*v for v in target)
        if length2 < 1: return target
        nearest = None
        for centre,radius in self.autopilot_obstacles():
            if sum((a-b)**2 for a,b in zip(target,centre)) < radius*radius: continue   # the target sits inside it
            t = sum(a*b for a,b in zip(centre,target))/length2
            if not 0 < t < 1: continue
            miss = [a*t-c for a,c in zip(target,centre)]
            gap = math.sqrt(sum(v*v for v in miss))
            if gap >= radius: continue
            distance = math.sqrt(sum(v*v for v in centre))
            if nearest is None or distance < nearest[0]: nearest = (distance,centre,radius,miss,gap)
        if nearest is None: return target
        _,centre,radius,miss,gap = nearest
        if gap < 1e-6:   # dead centre: go round to the side
            miss = [target[2],0.,-target[0]] if abs(target[0])+abs(target[2]) > 1e-6 else [1.,0.,0.]
            gap = math.sqrt(sum(v*v for v in miss))
        return [c+m/gap*radius*1.5 for c,m in zip(centre,miss)]

    def autopilot_clearance(self, dt):
        """Radio for clearance once in range, and again whenever it runs out; refused, say why once."""
        self.autopilot_request_in = max(0,self.autopilot_request_in-dt)
        if not self.autopilot_permitted():
            return
        if self.autopilot_said in ('refused','arrest','hostile'): self.autopilot_said = None
        distance = math.sqrt(sum(v*v for v in self.docking_port()[1]['position']))
        if (self.dock_clearance <= 0 and not self.docking_pending and self.autopilot_request_in <= 0
                and distance <= AUTOPILOT_CLEARANCE_RANGE):
            self.autopilot_request_in = 10.
            self.request_docking()

    def autopilot_long_range(self, dt, mass):
        """Beyond the handover: fly to the port's approach point (or straight in down the approach cone), round
        anything in the way, slowing to today's 70 m/s cap at the handover."""
        _,port,_ = self.docking_port()
        position,outward = port['position'],port['outward']
        permitted = self.autopilot_permitted()
        # Refused, it holds 100 m beyond the handover: outside an overwhelmed station's 2,500 m laser range.
        point = [c+o*(AUTOPILOT_HANDOVER+(0 if permitted else 100)) for c,o in zip(position,outward)]
        target = list(position) if permitted and stations.approach_angle(port) <= AUTODOCK_CONE else point
        look = self.autopilot_avoid(target)
        self.autopilot_turn(look,dt,mass)
        self.roll += max(-dt/mass,min(dt/mass,self.slot_error()))
        distance = math.sqrt(sum(v*v for v in position))
        if permitted:
            desired = min(AUTOPILOT_CRUISE/mass,70/mass+max(0,distance-AUTOPILOT_HANDOVER)*.1)
        else:
            gap = math.sqrt(sum(v*v for v in point))
            desired = min(AUTOPILOT_CRUISE/mass,gap*.2) if gap > 30 else 0
            if gap <= 30: self.autopilot_hold()
        # Off the nose, it slows and turns before closing in: nothing ahead at more than 20 degrees.
        lx,ly,lz = look
        off = math.atan2(math.hypot(lx,ly),lz)
        desired = 0 if off > .35 else desired*(1-off/.35)
        self.speed += max(-70*dt/mass,min(70*dt/mass,desired-self.speed))

    def jump(self):
        if self.broken_down:
            self.message = 'Drive disabled. Engineering 8 or distress Ctrl+E.'
            return
        if self.jump_charge: return
        w = self.p.waypoint
        if not w: self.message = 'Lock a course first (G, ENTER).'; return
        dist = galactic_distance(self.p.position,w['position'])
        cost = self.jump_fuel_to(w)
        allowed = self.mode == 'flight' or (self.mode == 'map' and self.map_return == 'flight')
        if not allowed:
            self.message = 'Launch or cancel cruise first.'
        elif dist < .001: self.message = 'Already at that coordinate.'
        elif cost > self.p.fuel:
            cruise = dist*.25*self.p.mass_factor
            self.message = (f'Jump requires {litres(cost)} of fuel; aboard {litres(self.p.fuel)}. '
                            +(f'T cruise: {litres(cruise)}, slower; or refuel.' if cruise <= self.p.fuel else 'Refuel (2 VMS) or skim a sun.'))
        elif not self.p.deep_space and (station := math.sqrt(sum(v*v for v in self.station))) < PATROL_RADIUS:
            # Station mass lock: you must leave the patrolled space before jumping.
            self.message = f'Station mass lock: fly beyond {PATROL_RADIUS:,} m (now {station:,.0f} m).'
        else:
            destination = dict(name=w['name'],position=w['position'][:],system=w['system'])
            self.jump_charge = dict(destination=destination,cost=cost,held=0.)
            self.mode = 'flight'
            self.autopilot_armed = self.autopilot_armed or self.autodock   # on through the jump, flying on arrival
            self.autodock = False
            self.message = 'Hold H 3 seconds to jump. Release cancels.'+(' Autopilot armed.' if self.autopilot_armed else '')

    def begin_cruise(self):
        if self.broken_down:
            self.message = 'Drive disabled. Engineering 8 or distress Ctrl+E.'
            return
        if self.mode == 'map' and self.map_return not in ('flight','cruise'):
            self.message = 'Launch first.'
            return
        w = self.p.waypoint
        if not w: self.message = 'Lock a course in Nav first.'; return
        dist = galactic_distance(self.p.position,w['position'])
        cost = dist*.25*self.p.mass_factor
        if dist < .001: self.message = 'Already at that coordinate.'; return
        if cost > self.p.fuel: self.message = f'Cruise requires {litres(cost)} of fuel.'; return
        if self.enemy: self.message = 'No cruise under attack.'; return
        self.cruise = dict(start=self.p.position[:],destination=dict(w),distance=dist,
                           elapsed=0.,duration=dist*CRUISE_SECONDS_PER_LY*self.p.mass_factor,
                           fuel=cost)
        self.cloaked = False
        self.mode = 'cruise'
        self.message = 'Cruising. T cancels; 1 map.'
        self.keys.clear()

    def update_cruise(self, dt):
        trip = self.cruise
        step = min(dt,trip['duration']-trip['elapsed'])
        fuel = trip['fuel'] * step/trip['duration']
        if fuel > self.p.fuel:
            self.arrive(self.p.position,None)
            self.message = 'Cruise halted: insufficient fuel.'
            return
        trip['elapsed'] += step
        self.p.fuel = max(0,self.p.fuel-fuel)
        fraction = min(1,trip['elapsed']/trip['duration'])
        self.p.position = [a+(b-a)*fraction for a,b in zip(trip['start'],trip['destination']['position'])]
        if fraction >= 1:
            destination = trip['destination']
            self.arrive(destination['position'],destination['system'])
            self.message = 'Cruise complete. Arrived at '+destination['name']+'.'
            if destination['system'] is not None:
                self.herbert_event('jumped')   # another system reached, as by a jump
                self.licence_skill('cruise')

    def arrive(self, position, system, from_hyperspace=False):
        self.p.position = list(position)
        self.p.deep_space = system is None
        if system is not None: self.p.system = system
        self.security_elapsed = self.security_dispatch = 0.
        self.surrendering = False
        self.station_laser_warning,self.station_laser_timer = False,15.
        self.enemy_police_system = None
        self.security_warning = 0
        self.launch(departure=False)
        if system is not None:
            # Hyperspace drops you outside the patrol zone, where pirates can be waiting.
            depth = PATROL_RADIUS+random.uniform(800,2000) if from_hyperspace else 2200.
            self.station = [random.uniform(-80,80),random.uniform(-50,50),depth]
            self.station_axis = unit_vector(self.station)
        name = SYSTEMS[system][0] if system is not None else f'Deep space ({position[0]:.2f}, {position[1]:.2f})'
        self.arrival = dict(name=name,remaining=5.)

    def update_planet(self, dt):
        if self.p.deep_space: return
        radius = self.planet_radius
        dist = math.sqrt(sum(v*v for v in self.planet))
        if dist < radius:
            self.damage(100*dt)
            self.speed = -20
        if dist < radius*4 and abs(self.speed) > 20:
            self.flyby_min = min(self.flyby_min,dist)
        elif self.flyby_min < radius*4:
            if radius*1.05 < self.flyby_min < radius*3 and self.speed > 20:
                extra = min(55,radius*30/max(radius,self.flyby_min))
                self.assist_speed = min(80,self.assist_speed+extra)
                self.speed += extra
            self.flyby_min = float('inf')

    def update_mines(self, dt):
        for mine in self.mine_objects[:]:
            mine[3] -= dt
            mine[4] -= dt
            if mine[4] <= 0:
                self.mine_objects.remove(mine)
                continue
            if mine[3] > 0: continue
            player_range = math.sqrt(sum(v*v for v in mine[:3]))
            enemy_range = math.dist(mine[:3],self.enemy[:3]) if self.enemy else float('inf')
            if (mine[5] == 'player' and enemy_range < 110) or (mine[5] != 'player' and player_range < 110):
                self.detonate_mine(mine)
                self.message = 'Mine detonated!'

    def detonate_mine(self, mine):
        """A mine goes off: it damages you, and destroys the pirate, within MINE_BLAST."""
        if mine in self.mine_objects: self.mine_objects.remove(mine)
        self.explode(mine,1.4)
        self.flash = .3
        if math.sqrt(sum(v*v for v in mine[:3])) < MINE_BLAST: self.damage(75)
        if self.enemy and math.dist(mine[:3],self.enemy[:3]) < MINE_BLAST: self.destroy_enemy()

    def draw_map(self):
        d,p = self.d,self.p
        d.text(30,75,'NAV / arrows select / TAB cursor / ENTER lock')
        d.text(30,105,'/ search  C coordinates  HOLD H jump  T cruise  G return')
        for n in range(11):
            x,y = 60+n*60,155+n*39
            d.line(x,155,x,545,(20,45,55))
            d.line(60,y,660,y,(20,45,55))
            if n%2 == 0:
                d.text(x-4,550,str(n),(100,145,155))
                d.text(30,y-8,str(n),(100,145,155))
        def plot(position): return 60+position[0]*60,155+position[1]*39
        for i,(name,_,_,_) in enumerate(SYSTEMS):
            x,y = plot(coordinates(i))
            d.rect(x-4,y-4,8,8,GOLD if i == self.target and not self.cursor_mode else GREEN)
            presence = getattr(self,'presence',None)
            count = sum(p['system'] == i and p['mode'] not in ('transit','deep-space') for p in presence.snapshot['players']) if presence and not solar_flare() else 0
            d.text(x+9,y-15,name+(f' [{count}]' if count else '')+(' beacon' if i in self.beacons() else ''))
        x,y = plot(p.position)
        d.rect(x-8,y-8,16,16,(140,185,255))
        d.text(x+12,y+7,'YOU',(140,185,255))
        if p.waypoint:
            wx,wy = plot(p.waypoint['position'])
            d.line(x,y,wx,wy,(90,100,140))
            d.rect(wx-11,wy-11,22,22,GOLD)
        w = self.selected_waypoint()
        wx,wy = plot(w['position'])
        d.line(wx-13,wy,wx+13,wy,GOLD); d.line(wx,wy-13,wx,wy+13,GOLD)
        dist = galactic_distance(p.position,w['position'])
        sec = dist*CRUISE_SECONDS_PER_LY*p.mass_factor
        info = [w['name'],f'X {w["position"][0]:.2f}  Y {w["position"][1]:.2f}',
                f'Distance {dist:.2f} LY',f'Jump fuel {litres(self.jump_fuel_to(w))}'+(' (beacon -10%)' if self.jump_fuel_to(w) < hyperspace_cost(dist)-1e-9 else ''),
                f'Cruise fuel {litres(dist*.25*p.mass_factor)}',f'Cruise ETA {int(sec//60)}m {int(sec%60)}s',f'Aboard {tank_text(p.fuel)}']
        if w['system'] is not None:
            i = w['system']; govt,pop,size = PROFILES[i]
            info += [SYSTEMS[i][1],f'Mech level {TECH[i]}',govt,
                     'I / Profile: full details',
                     'Docking: allowed' if self.station_allows(i) else 'Docking: refused']
        else: info += ['Uninhabited coordinates','No station or services']
        for i,line in enumerate(info): d.text(720,155+i*31,line,GOLD if i==0 else GREEN)
        if self.map_input:
            d.text(30,610,('Search planet: ' if self.map_input == 'search' else 'Coordinates X,Y: ')+self.map_text+'_',GOLD)
            if self.map_input == 'search':
                matches = [s[0] for s in SYSTEMS if self.map_text.casefold() in s[0].casefold()]
                d.text(30,645,'Matches: '+', '.join(matches),GREEN)
            else: d.text(30,645,'0 to 10 each. ENTER locks; Back cancels.')
        else:
            d.text(30,610,'Selection: '+('free coordinate cursor' if self.cursor_mode else 'planet list'))
            d.text(30,645,'Locked: '+(p.waypoint['name'] if p.waypoint else 'none'))

    def economy_line(self, system):
        """One line about a station's people and trade: a running event comes first."""
        for event in self.station_events():
            if event['system'] == system: return f'{event["title"].upper()}: {event["effect"]}.'
        report = self.economy_report(system)
        if not report: return 'Economy: awaiting market news.'
        ships = round(report['ships'])
        return (f'{report["population"]:.1f} bn people, {economy.prosperity_label(report["prosperity"]).lower()}, '
                f'{ships} ship{"" if ships == 1 else "s"} trading.')

    def draw_planet_profile(self):
        d,i = self.d,self.profile_system
        name,economy_name,_,_ = SYSTEMS[i]
        government,population,size = PROFILES[i]
        position = coordinates(i)
        d.text(35,85,'PLANET PROFILE / '+name.upper(),GOLD)
        facts = [f'Coordinates: {position[0]:.2f}, {position[1]:.2f}',
                 'Economy: '+economy_name,'Government: '+government,
                 f'Population: {self.economy_report(i)["population"] if self.economy_report(i) else population:.1f} billion',f'Diameter: {size:,} km',
                 f'Mech level: {TECH[i]}',
                 f'Police reserve: {self.p.station_police_remaining[i]}/{STATION_POLICE_CAPACITY}',
                ('Customs: minimal'+('; no trade tax' if VIEW else '')) if government in ('Lawless','Wartorn') else
                (f'Customs: regulated; trade tax {VIEW["tax"][i]*100:.1f}%' if VIEW else 'Customs: regulated; contraband can be seized'),
                 ('Docking: allowed' if self.station_allows(i) else 'Docking: refused')+(' / '+self.hostility_label(i) if self.station_hostilities[i] else '')]
        for row,line in enumerate(facts): d.text(35,140+row*31,line)
        d.text(35,410,'STATION FACILITIES',GOLD)
        for row,line in enumerate(['Fuel, hull service and equipment fitting',
                                   'Bank, cargo-bay rental and purchase',
                                   'Crymto exchange' if government in ('Lawless','Wartorn') else 'No Crymto exchange',
                                   'Daily cargo, inventory and workshop jobs',
                                   'Engineering training and fine payments']): d.text(35,440+row*27,line)
        blackout = solar_flare() and i != self.p.system
        if blackout: d.text(610,140,'MARKET / NO SIGNAL: SOLAR FLARE',(220,110,80))
        else: d.text(610,140,'MARKET / * sells for Crymto',GOLD)
        d.text(610,178,'COMMODITY              BUY  SELL')
        for row,good in enumerate(GOODS):
            prices = f'{static(4)} {static(5)}' if blackout else f'{quote(i,row):>4} {quote(i,row,False):>5}'
            d.text(610,210+row*27,f'{good+chr(42) if row in ILLEGAL else good:<20} {prices}',GOLD if row in ILLEGAL else GREEN)
        makes = ', '.join(GOODS[g] for g in economy.FACTORIES[economy_name]['output'])
        report = None if blackout else self.economy_report(i)
        if blackout: lines = ['Makes: '+makes,'Station news: '+static(18)]
        else:
            lines = ['Makes: '+makes]
            if report:
                lines.append(f'Prosperity: {economy.prosperity_label(report["prosperity"])}, {report["ships"]:.0f} ships trading')
                if report['wanted']: lines.append('Wanted: '+', '.join(GOODS[g] for g in report['wanted']))
                if report['surplus']: lines.append('Surplus: '+', '.join(GOODS[g] for g in report['surplus']))
            decree = self.latest_decree(i)
            if decree: lines.insert(1,'COUNCIL: '+decree['text'])
            for event in self.station_events():
                if event['system'] == i: lines.insert(0,f'{event["title"].upper()}: {event["effect"]}')
        rows = [(part,WANTED_COLOR if line[:1].isupper() and line.split(':')[0].isupper() else GREEN) for line in lines for part in textwrap.wrap(line,42)]
        for row,(line,color) in enumerate(rows[:5]): d.text(610,490+row*25,line,color)
        d.text(35,595,'I: map     LEFT / RIGHT: browse planets')

    def camera_vector(self, obj):
        x,y,z = obj[:3]
        roll = self.roll
        if self.rear_view: x,z,roll = -x,-z,-roll
        c,s = math.cos(roll),math.sin(roll)
        return x*c+y*s,-x*s+y*c,z

    def active_navigation(self):
        if self.nav == 'object' and self.nav_target:
            obj,label = self.nav_target
            if any(obj is item for item in self.asteroids+self.fragments+self.mine_objects+[self.sun]+self.check_objects()): return obj,label
        if self.nav == 'course' and self.p.waypoint:
            w = self.p.waypoint
            delta = [b-a for a,b in zip(self.p.position,w['position'])]
            if math.hypot(*delta) > .001:
                # Galactic X/Y map axes are shown as a compass bearing, not metres,
                # fixed in the world frame so turning the ship moves the bearing.
                bearing = (delta[0]*10000,0.,-delta[1]*10000)
                return [sum(bearing[i]*self.world_basis[i][j] for i in range(3)) for j in range(3)],w['name']+' / COURSE'
            if not self.p.deep_space: return self.station_beacon(),w['name']+' / PORT '+self.active_port()
            return [0.,0.,500.],w['name']+' / ARRIVED'
        if self.nav == 'asteroid':
            # the nearest rock, or ore and canisters on the scanner: a canister drifting far off never takes the beacon
            near = [f for f in self.fragments if sum(v*v for v in f[:3]) <= SCANNER_RANGE*SCANNER_RANGE]
            objects = self.asteroids+near
            if objects:
                nearest = min(objects,key=lambda r: sum(v*v for v in r[:3]))
                return nearest,'ASTEROID' if any(nearest is r for r in self.asteroids) else self.fragment_label(nearest)
        if self.nav == 'sun': return self.sun,'SUN'
        if self.nav == 'planet' and not self.p.deep_space: return self.planet,SYSTEMS[self.p.system][0].upper()
        if self.p.deep_space: return None,'DEEP SPACE'
        return self.station_beacon(),'STATION / PORT '+self.active_port()

    def guidance_lining_up(self):
        """True while Y guidance on the station is flying out to the port's axis first (outside its approach cone)."""
        if self.p.deep_space or not self.active_navigation()[1].startswith('STATION / PORT'): return False
        _,port,_ = self.docking_port()
        return stations.approach_angle(port) > stations.APPROACH_CONE

    def guidance_aim(self, target, label):
        """Where Y guidance turns the nose. For anything but the station, the target itself. For the station, a
        point on the active port's axis: from outside the approach cone, at least 300 m out (as the autopilot
        flies), to line you up first; inside it, halfway between you and the port, which glides you onto the axis
        as you close (the slot is 12 m across). Head on, that point is straight ahead of the port, as before."""
        if not label.startswith('STATION / PORT'): return list(target[:3])
        _,port,(_,_,out) = self.docking_port()
        ahead = max(out,300.) if self.guidance_lining_up() else max(out,0.)*.5
        return [c+o*ahead for c,o in zip(port['position'],port['outward'])]

    def station_beacon(self):
        """Where the STATION beacon points: the active (nearer) port's centre, so the marker, bearing, scanner and
        Y guidance bring you to the port you can dock at, never through the tube to the far one."""
        return list(stations.ports(self.station,self.station_axis)[self.active_port()]['position'])

    def scanner_contacts(self):
        contacts = []
        if not self.p.deep_space:
            contacts += [('station',self.station_beacon(),'STATION',GREEN),('planet',self.planet,SYSTEMS[self.p.system][0],(100,170,255))]
        ship = self.disabled_ship
        if ship and (ship.get('detected',True) or 'dsc' in self.p.equipment):
            contacts.append(('disabled',ship['object'],'DISABLED SHIP' if ship.get('detected',True) else 'DSC '+ship['ident'],GOLD))
        if self.enemy is not None:
            contacts.append(('ship',self.enemy,self.enemy_kind.upper(),RED if self.enemy_kind == 'pirate' else (120,170,255)))
        for mine in self.mine_objects:
            contacts.append(('object',mine,'MINE',RED))
        contacts += [('trader',t['object'],'TRADER '+t['name'].upper(),(205,205,215)) for t in self.traffic]
        for rock in self.asteroids: contacts.append(('object',rock,{8:'GOLD ROCK',9:'SILVER ROCK'}.get(rock[4] if len(rock) > 4 else 2,'ASTEROID'),GOLD))
        for ore in self.fragments: contacts.append(('object',ore,self.fragment_label(ore),(150,190,255)))
        contacts += [('player',p['object'],'PLAYER '+self.player_tag(p),(140,185,255)) for p in self.other_players.values()]
        contacts.append(('object',self.sun,'SUN',GOLD))
        contacts += [('object',beacon,'BEACON',GOLD) for beacon in self.check_objects()]
        return contacts

    def effective_radar_range(self):
        return self.radar_range if 'lrscan' in self.p.equipment else SCANNER_RANGE

    def toggle_radar_range(self):
        """Ctrl+L / RANGE: the long-range scanner switches the radar between 2.5 and 25 km."""
        if 'lrscan' not in self.p.equipment:
            self.message = 'Long-range scanner needed (outfitting, mech level 6).'
            return
        self.radar_range = SCANNER_RANGE if self.radar_range == LONG_RANGE else LONG_RANGE
        self.message = (f'Radar: long range, {LONG_RANGE//1000} km. Distress calls show at their true range.' if self.radar_range == LONG_RANGE
                        else 'Radar: short range, 2.5 km.')
        self.update_distress()

    @staticmethod
    def range_text(metres):
        return f'{metres:,.0f} m' if metres < 1000 else f'{metres/1000:.1f} km'

    def radar_readout(self):
        """The radar's bottom line: the selected contact and its range, or how to select one."""
        ship = self.disabled_ship
        if self.ship_target is not None:
            obj = self.ship_target
            label = (ship['ident'] if 'dsc' in self.p.equipment and ship.get('ident') else 'DISABLED') if ship and obj is ship['object'] else self.player_label(obj) or 'SHIP'
        elif self.nav_target and self.nav == 'object': obj,label = self.nav_target
        else: return 'TOP VIEW / click'
        return f'{label[:13]} {self.range_text(math.sqrt(sum(v*v for v in obj[:3])))}'

    def scanner_position(self, obj):
        x,_,z = self.camera_vector(obj)
        # Fixed radius (2.5 km, or 25 km on the long-range scanner). Contacts beyond it sit at its rim.
        scale = max(self.effective_radar_range(),math.hypot(x,z))
        return RADAR_CX+x/scale*85,RADAR_CY-z/scale*53

    def click(self, x, y):
        # The story window and the ticker come first. They change no game state, so they work while an inbox job blocks input.
        if self.ticker_click(x,y): return
        if getattr(self,'story',None):
            self.story_click(x,y)
            return
        if self.inbox_blocks_input(): return
        if self.herbert_panel_click(x,y): return
        px,py,pw,ph = COMMS_PANEL
        if self.comms_panel_open() and px <= x < px+pw and py <= y < py+ph:
            for bx,by,w,h,action in self.panel_buttons:
                if bx <= x < bx+w and by <= y < by+h: return action()
            if y >= py+ph-60: self.start_comms_typing()   # the type line
            return   # the panel covers what is under it
        for bx,by,w,h,action in reversed(self.buttons):
            if bx <= x <= bx+w and by <= y <= by+h:
                action()
                return
        if self.mode == 'map' and not self.map_input and 60 <= x <= 660 and 155 <= y <= 545:
            position = [(x-60)/60,(y-155)/39]
            nearest = min(range(8),key=lambda i:galactic_distance(position,coordinates(i)))
            if galactic_distance(position,coordinates(nearest)) < .25:
                self.target,self.cursor_mode = nearest,False
                self.map_cursor = coordinates(nearest)
            else:
                self.map_cursor = [round(n,2) for n in position]
                self.cursor_mode = True
            self.lock_waypoint()
            return
        left,top,width,height = cockpit.RADAR
        if self.mode != 'flight' or not (left <= x <= left+width and top <= y <= top+height): return
        choices = []
        for kind,obj,label,color in self.scanner_contacts():
            sx,sy = self.scanner_position(obj)
            distance = math.hypot(sx-x,sy-y)
            if distance <= 12: choices.append((distance,kind,obj,label))
        if not choices: return
        _,kind,obj,label = min(choices,key=lambda contact:contact[0])
        if kind in ('ship','disabled','player','trader'):
            self.ship_target = obj
            self.message = label+' selected and tracked. 5 clears.'
            self.licence_view('target')
        elif kind == 'object':
            self.nav = 'object'
            self.nav_target = (obj,label)
            self.message = label+' beacon selected.'
        elif kind in ('station','planet'):
            self.nav = kind
            self.message = label+' beacon selected.'

    def draw_marker(self, obj, label, color):
        """A navigation or target marker: a box on the object while it is well inside the canopy, else an arrow on
        the canopy's edge pointing the way to turn. Labels are kept inside the canopy."""
        d = self.d
        left,top,width,height = cockpit.VIEW
        right,bottom = left+width,top+height
        cx,cy = cockpit.VIEW_CENTRE
        def place(text, x, y):
            d.text(max(left+6,min(right-6-len(text)*11,x)),max(top+28,min(bottom-50,y)),text,color)
        vx,vy,vz = self.camera_vector(obj)
        projected = self.project(obj)
        if projected and left+30 <= projected[0] <= right-30 and top+45 <= projected[1] <= bottom-45:
            x,y,_ = projected
            d.fill(x-3,y-3,7,7,color)
            d.rect(x-10,y-10,20,20,color)
            place(label[:28],x+16,y-10)
            return
        if projected:
            dx,dy = projected[0]-cx,projected[1]-cy
        else:
            dx,dy = vx,vy
            if abs(dx)+abs(dy) < 1: dx,dy = 0,1
        length = math.hypot(dx,dy)
        if length < 1: dx,dy,length = 0,1,1
        dx,dy = dx/length,dy/length
        limit = min((width/2-30)/max(abs(dx),.0001),(height/2-34)/max(abs(dy),.0001))
        x,y = cx+dx*limit,cy+dy*limit
        bx,by = x-dx*18,y-dy*18
        d.line(x,y,bx-dy*8,by+dx*8,color)
        d.line(x,y,bx+dy*8,by-dx*8,color)
        d.line(bx-dy*8,by+dx*8,bx+dy*8,by-dx*8,color)
        place((label+(' / BEHIND: 4' if vz <= 0 else ''))[:34],x-140,y+14)

    def panel_box(self, rect, edge=PANEL_EDGE):
        x,y,w,h = rect
        self.d.fill(x,y,w,h,PANEL_FILL)
        self.d.rect(x,y,w,h,edge)

    def panel_bar(self, x, y, w, fraction, color, h=8):
        """A gauge bar: an outline w wide, filled to fraction (0 to 1)."""
        self.d.rect(x,y,w,h,PANEL_EDGE)
        fill = int(max(0,min(1,fraction))*(w-2))
        if fill > 0: self.d.fill(x+1,y+1,fill,h-2,color)

    def draw_heat_instrument(self):
        d = self.d
        x0,y0,w,h = cockpit.HEAT
        self.panel_box(cockpit.HEAT)
        color = RED if self.heat >= 90 else GOLD if self.heat >= 70 else GREEN
        d.text(x0+10,y0+4,f'HEAT {self.heat:.0f}% / LIMIT 90'[:21],color)
        d.text(x0+10,y0+25,f'SHIELDS {self.shield:.0f}%',color)
        bar = w-20
        d.rect(x0+10,y0+52,bar,8,PANEL_EDGE)
        d.fill(x0+11,y0+53,int(min(120,max(0,self.heat))/120*(bar-2)),6,color)
        d.line(x0+10+bar*90/120,y0+49,x0+10+bar*90/120,y0+63,GOLD)
        if self.mode != 'flight': return
        altitude = self.sun_altitude()
        if altitude < 2000:
            state,label = self.scoop_status()
            d.text(x0+10,y0+67,'INSIDE THE SUN' if altitude < 0 else f'SUN ALTITUDE {altitude:.0f} m'[:21],RED if altitude < 0 else GOLD)
            d.text(x0+10,y0+89,label[:21],GREEN if state == 'collecting' else DIM if state == 'none' else GOLD)
            return
        ore = self.ore_status()
        if ore:
            distance,label,ready = ore
            d.text(x0+10,y0+67,f'ORE {distance:.0f} m',GOLD)
            d.text(x0+10,y0+89,label[:21],GREEN if ready else GOLD)
            return
        d.text(x0+10,y0+67,f'SUN {altitude/1000:,.0f} km'[:21],DIM)
        d.text(x0+10,y0+89,self.scoop_status()[1][:21],DIM)

    def ore_status(self):
        """The nearest loose ore or canister and what the scoops need to collect it (None if nothing is loose)."""
        if not self.fragments: return None
        distance = min(math.sqrt(sum(v*v for v in f[:3])) for f in self.fragments)
        if distance > 2500: return None
        if 'scoops' not in self.p.equipment: return distance,'SCOOP: NOT FITTED',False
        if sum(self.p.cargo) >= self.p.capacity: return distance,'SCOOP: HOLD FULL',False
        if abs(self.speed) > 50: return distance,'SCOOP: SLOW BELOW 50',False
        if distance >= SCOOP_RANGE: return distance,f'SCOOP: CLOSE TO {SCOOP_RANGE} m',False
        if not self.below_nose(self.nearest_fragment()): return distance,'SCOOP: BRING IT BELOW THE NOSE',False
        return distance,f'SCOOP: COLLECTING {min(99,int(100*getattr(self,"scoop_progress",0.)/SCOOP_SECONDS))}%',True

    def draw_scanner(self):
        d = self.d
        x0,y0,w,h = cockpit.RADAR
        cx,cy = RADAR_CX,RADAR_CY
        self.panel_box(cockpit.RADAR)
        d.text(x0+10,y0+5,f'RADAR {self.effective_radar_range()/1000:g}km '+('AFT' if self.rear_view else 'FWD'),GREEN)
        d.line(cx-85,cy,cx+85,cy,(35,75,85))
        d.line(cx,cy-53,cx,cy+53,(35,75,85))
        d.line(cx-5,cy+6,cx,cy-5,(235,245,250))
        d.line(cx,cy-5,cx+5,cy+6,(235,245,250))
        d.text(cx-35,cy-60,'AHEAD',GREEN)
        d.text(cx-35,cy+38,'BEHIND',GREEN)
        if self.mode != 'flight':
            d.text(x0+10,y0+170,'IN TRANSIT',DIM)
            return
        if 'scanner' in self.faults:
            for _ in range(14):
                d.fill(random.randint(cx-95,cx+93),random.randint(cy-53,cy+49),3,2,(70,90,95))
            d.text(cx-71,cy-15,'SCANNER FAULT',RED)
        else:
            for kind,obj,label,color in self.scanner_contacts():
                x,y = self.scanner_position(obj)
                d.fill(x-3,y-3,6,6,color)
                if kind in ('ship','disabled','player','trader') and obj is self.ship_target: d.rect(x-7,y-7,14,14,GOLD)
        d.text(x0+10,y0+170,self.radar_readout()[:(w-20)//11],DIM)

    def draw_bearing(self):
        d = self.d
        x0,y0,w,h = cockpit.BEARING
        cx,cy = x0+w//2,y0+60
        self.panel_box(cockpit.BEARING)
        d.text(x0+10,y0+5,'TARGET BEARING',GOLD)
        d.line(cx-70,cy,cx+70,cy,PANEL_EDGE)
        d.line(cx,cy-30,cx,cy+30,PANEL_EDGE)
        d.rect(cx-6,cy-6,12,12,GREEN)
        if 'bearing' in self.faults:
            d.text(cx-82,cy-10,'BEARING OFFLINE',RED)
            return
        obj,label = (self.ship_target,'SHIP') if self.ship_target is not None else self.active_navigation()
        if obj is None: return
        x,y,z = self.camera_vector(obj)
        length = max(1,math.sqrt(x*x+y*y+z*z))
        px,py = cx+x/length*70,cy+y/length*26
        d.fill(px-4,py-4,8,8,GOLD)
        direction = ('RIGHT' if x > length*.03 else 'LEFT' if x < -length*.03 else '')
        direction += (' DOWN' if y > length*.03 else ' UP' if y < -length*.03 else '')
        d.text(x0+10,y0+94,'BEHIND: 4' if z < 0 else ('TURN '+direction.strip() if direction.strip() else 'ON HEADING'),GOLD)
        # Positive cockpit Y is downward, matching the view and arrow keys.

    def update_jump_charge(self, dt):
        charge = self.jump_charge
        if not charge: return
        if self.mode != 'flight' or ord('h') not in self.keys:
            self.jump_charge = None
            self.message = 'Hyperspace cancelled. Hold H for 3 seconds.'
            self.autopilot_jump_cancelled()
            return
        charge['held'] = min(3,charge['held']+dt)
        if charge['held'] < 3: return
        if self.p.fuel < charge['cost']:
            self.jump_charge = None
            self.message = 'Hyperspace cancelled: not enough fuel.'
            self.autopilot_jump_cancelled()
            return
        self.p.fuel = round(self.p.fuel-charge['cost'],5)
        self.jump_warp = dict(destination=charge['destination'],elapsed=0.)
        self.jump_charge = None
        self.mode = 'hyperspace'
        self.keys.clear()
        self.laser_flash = self.flash = 0
        self.message = 'Hyperspace transit to '+charge['destination']['name']+'.'

    def draw_hyperspace(self):
        """The jump's star streaks and destination, inside the canopy."""
        d = self.d
        elapsed = self.jump_warp['elapsed']
        cx,cy = cockpit.VIEW_CENTRE
        clip = bind(d.sdl,'SDL_RenderSetClipRect',C.c_int,[C.c_void_p,C.c_void_p])
        clip(d.r,(C.c_int*4)(*cockpit.VIEW))
        for i,star in enumerate(self.stars):
            angle = math.atan2(star[1],star[0])
            progress = ((i/len(self.stars))+elapsed*1.1)%1
            radius = 20+progress*progress*600
            tail = max(10,radius-(30+progress*130))
            c,s = math.cos(angle),math.sin(angle)
            d.line(cx+c*tail,cy+s*tail,cx+c*radius,cy+s*radius,(100,180+int(progress*65),230))
        clip(d.r,None)
        d.fill(cx-310,cy-44,620,88,(4,9,18))
        d.text(cx-104,cy-30,'H Y P E R S P A C E',GREEN)
        text = ('Destination: '+self.jump_warp['destination']['name'])[:54]
        d.text(cx-len(text)*11//2,cy+6,text,GOLD)

    def sun_altitude(self):
        return math.sqrt(sum(v*v for v in self.sun))-SUN_RADIUS

    def scoop_status(self):
        """Why fitted scoops are or are not collecting sun fuel right now."""
        altitude = self.sun_altitude()
        if 'scoops' not in self.p.equipment: return 'none','SCOOP: NOT FITTED'
        if self.p.fuel >= TANK: return 'full','SCOOP: TANK FULL'
        if altitude < 0: return 'low','SCOOP: CLIMB OUT'
        if altitude > SCOOP_ALTITUDE: return 'high',f'SCOOP: BELOW {SCOOP_ALTITUDE} m'
        if not SCOOP_SPEEDS[0] <= self.speed <= SCOOP_SPEEDS[1]: return 'speed',f'SCOOP: SPEED {SCOOP_SPEEDS[0]}-{SCOOP_SPEEDS[1]}'
        return 'collecting','SCOOP: COLLECTING'

    def rocks_left(self):
        """Rocks in this station's field: each one cut in the last ROCK_REGROW seconds is still missing."""
        if self.p.deep_space: return ROCK_FIELD
        now = time.time()
        cuts = self.p.rocks_cut[self.p.system]
        cuts[:] = [t for t in cuts if now-t < ROCK_REGROW]
        return ROCK_FIELD-len(cuts)

    def nearest_fragment(self):
        return min(self.fragments,key=lambda f: sum(v*v for v in f[:3]),default=None)

    def below_nose(self, fragment):
        """True if the piece is ahead and shows in the lower half of the forward view (same projection as the draw)."""
        if fragment is None or fragment[2] <= 0: return False
        x,y,z = fragment[:3]
        if z <= 5: return True
        c,s = math.cos(self.roll),math.sin(self.roll)
        return cockpit.VIEW_CENTRE[1]+(-x*s+y*c)*cockpit.VIEW_SCALE/z > cockpit.VIEW_CENTRE[1]

    def bounce_fragments(self):
        """Pieces that touch the hull anywhere but below the nose bounce off to just outside scoop range."""
        if 'scoops' not in self.p.equipment or sum(self.p.cargo) >= self.p.capacity or abs(self.speed) > 50: return False
        bounced = False
        for f in self.fragments:
            distance = math.sqrt(sum(v*v for v in f[:3]))
            if distance >= SCOOP_RANGE or self.below_nose(f): continue
            k = (SCOOP_RANGE+40)/distance if distance > 1e-6 else 0.
            if k: f[0],f[1],f[2] = f[0]*k,f[1]*k,f[2]*k
            else: f[2] = SCOOP_RANGE+40
            bounced = True
        if bounced: self.message = 'Bounced off the hull. Bring it below the nose.'
        return bounced

    def auto_scoop_ore(self, dt=0.):
        """Fitted scoops draw the nearest piece in while you fly slowly close by: SCOOP_SECONDS a tonne."""
        if self.bounce_fragments(): self.scoop_progress = 0.
        status = self.ore_status()
        if status is None or not status[2]:
            self.scoop_progress = 0.
            return
        self.scoop_progress = getattr(self,'scoop_progress',0.)+dt
        if self.scoop_progress >= SCOOP_SECONDS:
            self.scoop_progress = 0.
            self.collect_fragment(self.nearest_fragment())

    def fragment_label(self, fragment):
        """Rock fragments show their ore; a ship's cargo canister keeps its contents hidden until scooped."""
        if len(fragment) > 4 and fragment[4] == 'canister': return 'CANISTER'
        return {8:'GOLD',9:'SILVER'}.get(fragment[3] if len(fragment) > 3 else 2,'ORE')

    def collect_fragment(self, fragment):
        good = fragment[3] if len(fragment) > 3 else 2
        canister = len(fragment) > 4 and fragment[4] == 'canister'
        self.p.add_cargo(good)
        self.fragments.remove(fragment)
        what = f'canister: 1 crate of {GOODS[good].lower()}' if canister else f'1 crate of {GOODS[good].lower()}'
        self.message = f'Scooped {what}. {crates(self.p.cargo[good])} aboard, hold {sum(self.p.cargo)}/{crates(self.p.capacity)}.'
        self.licence_skill('scooping')

    def scoop(self):
        """O: say what the scoops are doing (they collect by themselves)."""
        if 'scoops' not in self.p.equipment:
            self.message = 'ECS required.'
            return
        status = self.ore_status()
        if status is None or status[0] >= SCOOP_RANGE: self.message = f'Fly within {SCOOP_RANGE} m of an ore fragment.'
        elif not status[2] and 'BELOW' in status[1]: self.message = 'Bring it below the nose.'
        elif sum(self.p.cargo) >= self.p.capacity: self.message = 'Cargo hold full.'
        elif abs(self.speed) > 50: self.message = 'Slow below 50 to collect ore.'
        else: self.message = f'Drawing in ore: {status[1].split()[-1]}. Hold course; each crate takes {SCOOP_SECONDS:.0f} s.'

    def project(self, obj):
        x,y,z = obj[:3]
        roll = self.roll
        if self.rear_view:
            x,z,roll = -x,-z,-roll
        if z <= 5: return None
        c,s = math.cos(roll), math.sin(roll)
        cx,cy = cockpit.VIEW_CENTRE
        scale = cockpit.VIEW_SCALE/z
        return cx+(x*c+y*s)*scale, cy+(-x*s+y*c)*scale, scale

    def on_target(self, obj, radius=32):
        projected = self.project(obj)
        cx,cy = cockpit.VIEW_CENTRE
        return projected is not None and abs(projected[0]-cx) < radius and abs(projected[1]-cy) < radius

    def turn_world(self, yaw, pitch):
        # Rotate every relative vector by the inverse cockpit turn. This
        # preserves ranges: steering changes heading rather than strafing.
        c,s = math.cos(self.roll),math.sin(self.roll)
        cy,sy,cp,sp = math.cos(yaw),math.sin(yaw),math.cos(pitch),math.sin(pitch)
        objects = [self.station,self.station_axis,self.sun,self.planet] + self.world_basis + self.stars + self.asteroids + self.fragments + self.mine_objects + [t['object'] for t in self.traffic]
        if self.enemy: objects.append(self.enemy)
        if self.enemy_shot: objects.append(self.enemy_shot['position'])
        if self.disabled_ship: objects.append(self.disabled_ship['object'])
        # Headings turn with the world (they are directions: move_world leaves them alone).
        objects += [t[key] for t in self.traffic for key in ('facing','up') if key in t]
        if self.enemy and self.enemy_facing is not None: objects += [self.enemy_facing,self.enemy_up]
        if self.disabled_ship and 'facing' in self.disabled_ship: objects += [self.disabled_ship['facing'],self.disabled_ship['up']]
        objects += [p[key] for p in self.other_players.values() for key in ('facing','up') if key in p]   # until the next presence update
        objects += [e['position'] for e in self.explosions]+[m['position'] for m in self.missiles_in_flight]+self.check_objects()
        for obj in objects:
            x,y,z = obj[:3]
            x,y = x*c+y*s,-x*s+y*c
            x,z = x*cy-z*sy,x*sy+z*cy
            y,z = y*cp-z*sp,y*sp+z*cp
            obj[0],obj[1],obj[2] = x*c-y*s,x*s+y*c,z
        self.station_axis[:] = unit_vector(self.station_axis)

    def move_world(self, dx, dy, dz):
        for obj in [self.station,self.sun,self.planet] + ([self.enemy_shot['position']] if self.enemy_shot else []) + ([self.disabled_ship['object']] if self.disabled_ship else []) + self.asteroids + self.fragments + self.mine_objects + [t['object'] for t in self.traffic] + [e['position'] for e in self.explosions] + [m['position'] for m in self.missiles_in_flight] + self.check_objects():
            obj[0] -= dx
            obj[1] -= dy
            obj[2] -= dz

    def _update_simulation(self, dt):
        if self.mode == 'departure':
            self.departure_remaining = max(0,self.departure_remaining-dt)
            if self.departure_remaining == 0:
                self.message = 'Departure clearance granted. L launches.'
                self.radio('STATION CONTROL',text='Departure clearance granted.')
            return
        if self.mode in ('flight','cruise'): self.rescue_cooldown = max(0,self.rescue_cooldown-dt)
        if self.arrival:
            self.arrival['remaining'] -= dt
            if self.arrival['remaining'] <= 0: self.arrival = None
        if self.jump_charge and (self.mode != 'flight' or ord('h') not in self.keys):
            self.jump_charge = None
            self.message = 'Hyperspace cancelled: H released.'
            self.autopilot_jump_cancelled()
        if self.mode == 'hyperspace':
            self.jump_warp['elapsed'] += dt
            if self.jump_warp['elapsed'] >= 1.6:
                destination = self.jump_warp['destination']
                self.p.jumps += 1
                self.arrive(destination['position'],destination['system'],from_hyperspace=True)
                self.message = 'Arrived at '+destination['name']+'.'
                if self.autopilot_armed:
                    self.autopilot_armed = False
                    if self.p.deep_space: self.message += ' Autopilot off: no station in deep space.'
                    else:
                        self.autopilot_engage()
                        self.message += ' Autopilot flying you in. D or controls cancel.'
                self.herbert_event('jumped')
                self.licence_skill('jump')
            return
        if self.mode == 'cruise':
            self.update_cruise(dt)
            return
        if self.mode != 'flight': return
        self.dock_clearance = max(0,self.dock_clearance-dt)
        if self.docking_pending > 0:
            self.docking_pending = max(0,self.docking_pending-dt)
            if self.docking_pending == 0:
                if self.arrest_pending():
                    self.surrender()   # the police stand down, so nothing blocks the port (they used to keep shooting)
                    self.message = 'STATION CONTROL: cleared to surrender. Police stand down. You will be ARRESTED on docking.'; self.radio('STATION CONTROL','safety')
                elif self.station_allows():
                    self.dock_clearance = 120
                    self.message = 'Docking clearance granted: 120s.'
                    self.radio('STATION CONTROL')
                    self.herbert_event('clearance')
                else: self.message = 'Docking clearance refused: wanted status.'; self.radio('STATION CONTROL','safety')
        if self.breakdown_in is not None:
            self.breakdown_in -= dt
            if self.breakdown_in <= 0:
                self.breakdown_in = None
                self.broken_down = True
                self.autodock = self.autopilot_armed = False
                self.jump_charge = None
                self.speed = 0
                self.message = 'DRIVE BREAKDOWN. 8 repair, Ctrl+E rescue.'
        self.update_station_security(dt)
        self.assist_spawn_timer -= dt
        if self.assist_spawn_timer <= 0 and self.disabled_ship is None and self.enemy is None and math.sqrt(sum(v*v for v in self.station)) > 1000:
            self.spawn_distress()
        self.update_distress()
        self.cooldown = max(0,self.cooldown-dt)
        self.flash = max(0,self.flash-dt)
        self.laser_flash = max(0,self.laser_flash-dt)
        self.update_explosions_and_missiles(dt)
        if self.mode == 'flight':
            self.update_faults(dt)
            self.update_disabled_ship(dt)
        if self.p.hull <= 0:
            self.mode = 'dead'
            return
        self.jamming = max(0,self.jamming-dt)
        self.jammer_cooldown = max(0,self.jammer_cooldown-dt)
        self.assist_speed = max(0,self.assist_speed-dt*.8)
        if self.cloaked:
            self.p.fuel = max(0,self.p.fuel-.012*dt)
            if self.p.fuel == 0: self.cloaked = False
        mass = self.p.mass_factor
        self.station_angle = (self.station_angle + 0.25*dt) % (2*math.pi)
        if self.autopilot_armed and not self.jump_charge: self.autopilot_armed = False   # its jump is gone
        if (self.autodock or self.autopilot_armed) and self.enemy:
            # It never flies you into a fight, and doesn't switch itself back on: C again once you're clear.
            self.autodock = self.autopilot_armed = False
            self.message = 'Autopilot off: under attack.'
        if self.autodock: self.autopilot_clearance(dt)
        back = None   # the Autopilot backing out of the security zone, refused: this tick's move along the port's axis
        if self.autodock and self.autopilot_far():
            self.autopilot_long_range(dt,mass)
            dx,dy = 0.,0.
        elif self.autodock:
            _,port,(_,_,z) = self.docking_port()
            position,outward = port['position'],port['outward']
            lined_up = stations.approach_angle(port) <= AUTODOCK_CONE
            if lined_up:
                # On the approach: nose on the port, strafe onto its axis line (the point level with us), close in.
                look = position
                x,y,_ = [c+o*z for c,o in zip(position,outward)]
            else:
                # Off to the side: first fly out to the axis, at least 300 m in front of the port. The path stays
                # in front of the port's face, clear of the hull.
                look = [c+o*max(z,300.) for c,o in zip(position,outward)]
            # Turn the nose with the player's own turning path (as approach guidance does).
            yaw_error,pitch_error = self.autopilot_turn(look,dt,mass)
            facing = abs(yaw_error) < .05 and abs(pitch_error) < .05
            self.roll += max(-dt/mass,min(dt/mass,self.slot_error()))
            limit = 80*dt/mass
            if lined_up:
                dx,dy = max(-limit,min(limit,x*dt*2/mass)),max(-limit,min(limit,y*dt*2/mass))
                desired = min(70/mass,max(12,(z-60)*0.22))
                if z < 150: desired = 12
                if z < 130 and (abs(x)>12 or abs(y)>5 or abs(self.slot_error())>0.12): desired = 0
            else:
                dx,dy = 0.,0.
                desired = min(70/mass,max(12,math.sqrt(sum(v*v for v in look))*.2))
            if not facing: desired = 0   # only close in once the nose is on the mark
            if self.dock_clearance <= 0: desired = 0
            if not self.autopilot_permitted():   # refused or withdrawn on the way in: stop and say why
                desired = 0
                if not self.autopilot_backed_off() and abs(self.speed) < .5:
                    # Inside the security zone: back straight out along the port's axis, so a ship left there
                    # stopped with no clearance never draws the station's no-clearance fine.
                    back = [o*AUTOPILOT_BACK_OFF_SPEED/mass*dt for o in outward]
                self.autopilot_hold('here')
            self.speed += max(-70*dt/mass,min(70*dt/mass,desired-self.speed))
        else:
            self.speed = max(-60/mass,min(180/mass+self.assist_speed,self.speed+((ord('w') in self.keys)-(ord('s') in self.keys))*70*dt/mass))
            precision = (.2 if self.fine_control else 1.)*self.handling()
            # Classic steering: LEFT/RIGHT roll, UP/DOWN pitch to make the turn; Q/E are the rudder.
            self.roll += ((RIGHT in self.keys)-(LEFT in self.keys))*dt/mass*precision
            yaw = ((ord('e') in self.keys)-(ord('q') in self.keys))*.65*dt/mass*precision
            pitch = ((DOWN in self.keys)-(UP in self.keys))*.5*dt/mass*precision
            if not self.broken_down and self.p.fuel > 0:
                self.turn_world(yaw,pitch)
            dx,dy = 0.,0.
        if self.course_assist and self.guidance_down():
            self.course_assist = False
            self.message = GUIDANCE_DOWN[self.guidance_down()]
        if self.course_assist and not self.autodock:
            target,label = self.active_navigation()
            remote = self.nav == 'course' and self.p.waypoint and galactic_distance(self.p.position,self.p.waypoint['position']) > .001
            # Y will not engage on a target behind you. Once on, the station's port is never 'behind': lining up on
            # its axis swings the port out past the side, and guidance then turns you back onto it.
            fresh,self.guidance_fresh = self.guidance_fresh,False
            if target is None or remote or (target[2] <= 0 and (fresh or not label.startswith('STATION / PORT'))):
                self.course_assist = False
                self.message = 'Guidance needs a local target ahead.'
            else:
                x,y,z = self.guidance_aim(target,label)
                c,s = math.cos(self.roll),math.sin(self.roll)
                x,y = x*c+y*s,-x*s+y*c
                turn = self.handling()
                yaw = max(-.65*dt/mass*turn,min(.65*dt/mass*turn,math.atan2(x,z)))
                pitch = max(-.5*dt/mass*turn,min(.5*dt/mass*turn,math.atan2(y,math.hypot(x,z))))
                if not self.broken_down and self.p.fuel > 0: self.turn_world(yaw,pitch)
        if self.broken_down: self.speed,dx,dy,back = 0,0,0,None
        dz = self.speed*dt
        if back: dx,dy,dz = back
        required = math.sqrt(dx*dx+dy*dy+dz*dz)*THRUST_FUEL_PER_METRE*mass
        if required > self.p.fuel and required:
            factor = self.p.fuel/required
            dx,dy,dz = dx*factor,dy*factor,dz*factor
            self.speed *= factor
        self.p.fuel = max(0,self.p.fuel-required)
        if self.p.fuel == 0 and not self.broken_down:
            self.autodock = False
            self.message = 'Fuel exhausted. Ctrl+E: distress call.'
        ship_previous = []
        if self.enemy: ship_previous.append(('enemy',self.enemy,self.enemy[:3]))
        # The enemy's true motion this frame is its motion relative to you plus your own (dx,dy,dz): the relative
        # block below keeps it near you, so a tail-chasing pirate faces your way.
        enemy_before = (self.enemy,self.enemy[:3]) if self.enemy else None
        if self.disabled_ship: ship_previous.append(('disabled',self.disabled_ship['object'],self.disabled_ship['object'][:]))
        self.move_world(dx,dy,dz)
        if self.enemy:
            self.enemy[0] -= dx
            self.enemy[1] -= dy
            self.enemy[2] -= dz
        self.ship_collisions(ship_previous)
        if self.mode == 'dead': return
        _,port,(px,py,pz) = self.docking_port()
        if pz <= 65 and math.hypot(px,py) < 110 and pz > -100:
            if self.autodock and not self.autopilot_permitted():
                # The last metres: a fine or a withdrawal now still stops it at the port's mouth, never inside. It
                # puts the ship back at 66 m out (up to about a metre: no damage), where a stopped ship is not station
                # contact; from there it backs out past AUTOPILOT_HOLD_OFF before it hands back (the hold below).
                for i in range(3): self.station[i] -= (66-pz)*port['outward'][i]
                self.speed = 0
                self.autopilot_hold('at the port')
            elif self.docking_safe(): self.dock(); return
            else:
                self.damage(5+abs(self.speed)*.2 if abs(self.speed) <= 25 else 35+abs(self.speed)*.7)
                # Bounce back to 130 m out in front of the port.
                for i in range(3): self.station[i] -= (130-pz)*port['outward'][i]
                self.speed = 0
                self.autodock = False
                self.course_assist = False
                self.message = 'Station contact! Ctrl+F fine steering; centre slot, roll +/-14deg, speed 1-25; R clearance.'
                if self.mode == 'dead': return
        # Rocks can damage the ship; fragments drift past if not collected.
        for rock in self.asteroids[:]:
            if rock[2] < 35:
                if abs(rock[0]) < 45 and abs(rock[1]) < 45: self.damage(40)
                self.asteroids.remove(rock)
        if self.mode == 'dead': return
        self.update_planet(dt)
        if self.mode == 'dead': return
        self.update_mines(dt)
        if self.mode == 'dead': return
        self.update_traffic(dt)
        self.fragments[:] = [f for f in self.fragments if sum(v*v for v in f[:3]) <= FRAGMENT_KEEP**2]
        for star in self.stars:
            star[0] -= dx*0.5
            star[1] -= dy*0.5
            star[2] -= (self.speed+12)*dt
            if abs(star[2]) > 1800 or abs(star[0]) > 1800 or abs(star[1]) > 1200:
                star[:] = [random.uniform(-1000,1000),random.uniform(-650,650),1800 if self.speed+12 >= 0 else -1800]
        sun_range = math.sqrt(sum(v*v for v in self.sun))
        if sun_range < 600:
            old_heat = self.heat
            self.heat = min(120,self.heat + (6 if sun_range > 250 else 30)*(.6 if self.shield > 0 else 1)*dt)
            if old_heat < 70 <= self.heat: self.message = 'THERMAL WARNING: shields degrading. Leave the sun!'
            if old_heat < 90 <= self.heat: self.message = 'THERMAL WARNING: overheating! Turn away from the sun!'
            if self.scoop_status()[0] == 'collecting':
                if self.p.fuel < TANK and not self.message.startswith('Sun skimming'):
                    self.message = 'Sun skimming: collecting fuel. Watch the heat!'
                self.p.fuel = min(TANK,self.p.fuel+0.15*dt)
            if self.heat > 70: self.damage((2+(self.heat-70)*.25)*dt)
            if self.mode == 'dead': return
        else: self.heat = max(0,self.heat-10*dt)
        self.auto_scoop_ore(dt)
        self.spawn -= dt
        patrolled = self.in_patrol_zone()
        # A pirate stays in sight inside the patrol zone but holds its fire (and its mines) there.
        held = bool(self.enemy) and self.enemy_kind == 'pirate' and patrolled
        if held and not getattr(self,'pirate_held',False): self.message = 'Pirate holds fire: station patrol zone.'
        elif not held and getattr(self,'pirate_held',False) and self.enemy and self.enemy_kind == 'pirate':
            self.message = 'Pirate attacks: you left the patrol zone.'
        self.pirate_held = held
        if self.spawn <= 0 and not self.enemy and self.station[2] > 450:
            if self.p.fine > 0 and not self.surrendering and random.random() < .5 and self.p.station_police_remaining[self.p.system] > 0 and not self.p.deep_space:
                self.dispatch_station_police()
            elif patrolled: self.spawn = 5
            elif self.p.charter and random.random() < CHARTER_ESCORT:
                self.spawn = 30
                self.notice('Charter patrol turned a pirate away (until Operator rank).')
            else:
                self.enemy_kind = 'pirate'
                self.enemy = [random.uniform(-120,120),random.uniform(-70,70),-850. if random.random()<.3 else 850.,6,0.]
                self.dress_enemy()
                self.pirate_tailing,self.pirate_passing = 0.,False
                self.message = 'Hostile contact! SPACE lasers, M missile. On your tail? Brake hard.'
                self.radio('UNKNOWN SHIP','routine',random.choice(PIRATE_TAUNTS))
                self.checkpoint()
        if self.enemy:
            e = self.enemy
            wobble = (math.sin(time.monotonic()*1.7)*25*dt,math.cos(time.monotonic()*1.3)*20*dt,0.)
            e[0] += wobble[0]
            e[1] += wobble[1]
            # It closes to its station gradually and never snaps back: turning really does swing it round.
            ahead,behind = PIRATE_HOLD
            if self.enemy_kind == 'pirate' and getattr(self,'pirate_passing',False):
                e[2] += 220*dt
                lateral = math.hypot(e[0],e[1])
                if lateral < 90:   # it swings wide to pass you, not through you
                    ux,uy = (e[0]/lateral,e[1]/lateral) if lateral > 1 else (1.,0.)
                    e[0],e[1] = e[0]+ux*400*dt,e[1]+uy*400*dt
                if e[2] > 350: self.pirate_passing = False
            elif e[2] > ahead: e[2] = max(ahead,e[2]-20*dt)
            elif e[2] < behind: e[2] = min(behind,e[2]+120*dt)
            if self.enemy_kind == 'pirate' and e[2] < 0 and not getattr(self,'pirate_passing',False):
                self.pirate_tailing = getattr(self,'pirate_tailing',0.)+dt
                braked = self.speed <= PIRATE_BRAKE
                if braked or self.pirate_tailing >= PIRATE_PASS:
                    self.pirate_passing,self.pirate_tailing = True,0.
                    self.message = 'The pirate overshoots. Get it in your sights!' if braked else 'The pirate makes a firing pass and overshoots.'
            elif e[2] >= 0: self.pirate_tailing = 0.
            self.npc_mine_timer -= dt
            if self.npc_mine_timer <= 0 and e[2] > 200 and self.enemy_kind == 'pirate' and not held:
                self.mine_objects.append([e[0],e[1],e[2]-40,1.5,75.,'pirate'])
                self.npc_mine_timer = 30
                self.message = 'Mine detected ahead!'
            e[4] += dt
            if self.cloaked or held: e[4] = 0
            if e[4] >= (6 if self.jamming else 2):
                e[4] = 0
                self.enemy_shot = dict(position=e[:3],kind=self.enemy_kind,remaining=.25)
                self.damage(7 if abs(e[0])<250 and abs(e[1])<180 else 2)
                if self.mode == 'dead': return
        if enemy_before and self.enemy is enemy_before[0] and self.enemy_facing is not None:
            # The hover wobble is a jiggle, not where the ship is going: it is left out of the heading.
            self.steer_facing(self.enemy_facing,self.enemy_up,[a-b+m-w for a,b,m,w in zip(self.enemy[:3],enemy_before[1],(dx,dy,dz),wobble)],dt)
        self.ship_collisions(ship_previous)
        if self.mode == 'dead': return
        if 32 in self.keys and self.cooldown <= 0:
            self.fire_laser()
        self.shield = min(100,self.shield+(0 if sun_range < 600 else dt)*(3 if 'energy' in self.p.equipment else 1.5)*(0.3 if self.cloaked else 1))
        if self.p.hull <= 0: self.mode = 'dead'
        self.update_jump_charge(dt)

    def fire_laser(self):
        if self.rear_view and 'rear' not in self.p.equipment:
            self.cooldown = .3
            self.message = 'No rear laser fitted (outfitting).'
            return
        self.cloaked = False
        self.cancel_surrender('weapons fired.')
        if 'laser' in self.faults and random.random() < .5:
            self.cooldown = .8
            self.message = 'LASER MALFUNCTION: damaged emitter misfired.'
            return
        weapon = self.p.rear_laser if self.rear_view else self.p.laser
        delay,power = LASERS[weapon]
        self.cooldown,self.laser_flash = delay,.09
        candidates = []
        if self.enemy: candidates.append(('ship',self.enemy))
        if self.disabled_ship: candidates.append(('disabled',self.disabled_ship['object']))
        candidates += [('trader',t['object']) for t in self.traffic]
        if not self.p.deep_space: candidates.append(('station',self.station))
        candidates += [('player',p['object']) for p in self.other_players.values()]
        candidates += [('asteroid',rock) for rock in self.asteroids]
        candidates += [('mine',mine) for mine in self.mine_objects]
        hits = [(depth,kind,obj) for kind,obj in candidates if (depth := self.laser_hit_depth(obj,kind)) is not None]
        if not hits: return
        _,kind,obj = min(hits,key=lambda hit:hit[0])
        if kind == 'player':
            self.message = 'Player combat is not enabled yet.'
        elif kind == 'ship':
            obj[3] -= power
            if obj[3] <= 0: self.destroy_enemy()
        elif kind == 'disabled':
            self.disabled_ship['hull'] -= power*8
            if self.disabled_ship['hull'] <= 0:
                self.explode(obj)
                # The wreck spills cargo canisters that fitted scoops can collect.
                self.spill_cargo(obj,[random.choice((0,1,3,4,5,5,6,8)) for _ in range(random.randint(2,4))])
                self.disabled_ship = self.ship_target = None
                self.p.kills += 1
                lawful = not self.p.deep_space and PROFILES[self.p.system][0] not in ('Lawless','Wartorn')
                if lawful: self.p.fine += 100
                self.message = 'Disabled ship destroyed: cargo canisters spilled.'+(' 100 cr fine.' if lawful else ' Fly slowly to scoop.')
                self.checkpoint()
            else: self.disabled_ship_struck()
        elif kind == 'trader':
            self.trader_struck(next(t for t in self.traffic if t['object'] is obj),power)
        elif kind == 'station':
            self.station_struck()
        elif kind == 'asteroid':
            self.cut_rock(obj,weapon)
        elif kind == 'mine':
            self.detonate_mine(obj)
            self.message = 'Mine shot: it blew up.'

    def trade_quote(self, good, buy):
        """The price you pay or get right now. Pressing B (or S) again and again on the same cargo keeps one
        price for the whole deal; it ends when you pick other cargo, switch between buying and selling,
        pause for DEAL_PAUSE seconds or leave the station. Your own trades during a visit only ever move
        prices against you: selling back what you just bought is priced as if you had not bought it."""
        system = self.p.system
        lock = getattr(self,'trade_lock',None)
        if lock and lock['key'] == (system,good,buy) and time.monotonic()-lock['at'] < DEAL_PAUSE: return lock['value']
        fresh = quote(system,good,buy)
        own = getattr(self,'visit_trades',{}).get((system,good),0)
        if not own: return fresh
        undone = quote(system,good,buy,stock=max(0,stock_level(system,good)-own))
        return max(fresh,undone) if buy else min(fresh,undone)

    def end_trading_visit(self):
        self.trade_lock,self.visit_trades = None,{}

    def market_trade(self, good, buy, **options):
        """Trade with the station and tell the market (shared online) about the stock change."""
        stock = self.p.stock[self.p.system]
        before = stock[good]
        held = self.p.cargo[good]
        value = self.trade_quote(good,buy)
        profit_before = self.p.trade_profit
        result = self.p.trade(good,buy,value=value,**options)
        if stock[good] != before:
            key = (self.p.system,good)
            if not hasattr(self,'visit_trades'): self.visit_trades = {}
            self.visit_trades[key] = self.visit_trades.get(key,0)+stock[good]-before
            self.trade_lock = dict(key=(self.p.system,good,buy),value=value,at=time.monotonic())
            if self.market_client:
                self.market_client.queue_trade(self.p.system,good,stock[good]-before)
                if good in ILLEGAL and not buy: self.report_contraband(delivered=(good,stock[good]-before))
            if buy and not options.get('use_crymto'): result += self.resale_hint(good,value)
        if self.p.trade_profit > profit_before: self.licence_skill('trading')
        if self.p.cargo[good] != held:
            if buy: self.herbert_event('bought')
            else:
                self.sale_profit += self.p.trade_log[-1].get('profit',0) if self.p.trade_log else 0
                self.sale_pending = True
                if self.p.cargo[good] == 0 or sum(self.p.cargo) == 0: self.herbert_report_sales()
        return result

    def resale_hint(self, good, paid):
        """After a purchase: the best sale known within a full tank and the profit a tonne, or a plain warning."""
        if solar_flare(): return ' (Solar flare: no resale prices.)'
        best = self.best_sale_in_range(good)
        if best is None or best[0] <= paid:
            return f' WARNING: no known buyer in range pays over {paid} cr.'
        price,system = best
        return f' Best known sale: {price} cr at {SYSTEMS[system][0]} (+{price-paid} a crate).'

    def update_market(self):
        """Advance bot trading and station economies, keep prices tied to station stock, and show traders at this station."""
        global STOCK, VIEW
        STOCK = self.p.stock
        now = time.time()
        known = {s['id']:s for s in self.shipments}
        here = None if self.p.deep_space else self.p.system
        if self.market_client:
            self.market_client.here = here
            snap = self.market_client.take()
            if snap:
                for row,fresh in zip(self.p.stock,snap['stock']): row[:] = fresh
                self.shipments,self.market_offset = snap['shipments'],snap['now']-now
                if type(snap.get('economy')) is list and len(snap['economy']) == 8: self.economy_reports = snap['economy']
                if isinstance(snap.get('reports'),dict): self.report_averages = snap['reports']
                VIEW = view_from(snap)
                take_calm(snap)
        elif now-self.market_at >= 1 or self.market is None or self.market.state['stock'] is not self.p.stock:
            # Offline the game runs its own copy of the market, once a second.
            if self.market is None or self.market.state['stock'] is not self.p.stock:
                self.market = new_market(dict(stock=self.p.stock,shipments=[],next_trade=None,seq=0,seed=uuid.uuid4().hex))
            if here is not None: self.market.visit(here,'you',now)
            self.market.advance(now)
            self.market_at = now
            self.shipments,self.market_offset = list(self.market.state['shipments']),0.
            snap = self.market.snapshot(now)
            self.economy_reports = snap['economy']
            VIEW = view_from(snap)
            take_calm(snap)
        self.announce_events(now)
        if self.mode in ('market','vms') and not self.p.deep_space:
            here,current = self.p.system,{s['id'] for s in self.shipments}
            for s in self.shipments:
                if s['id'] not in known and s['source'] == here and s['depart'] >= now+self.market_offset-10:
                    self.notice(f'Trader {s["name"]} launched with {crates(s["n"])} of {GOODS[s["good"]].lower()}.')
            for sid,s in known.items():
                if sid not in current and s['dest'] == here and s['arrive'] <= now+self.market_offset+5:
                    self.notice(f'Trader {s["name"]} docked and unloaded {crates(s["n"])} of {GOODS[s["good"]].lower()}.')

    def station_events(self, now=None):
        """Demand events running now (famine, plague, booms...). The same for every commander."""
        return economy.events_at(time.time() if now is None else now,ECONOMY_PROFILES)

    def tax_label(self, system):
        """The station's trade tax for the exchange header (nothing from a market without a Council)."""
        if not VIEW: return ''
        return ' / NO TAX' if PROFILES[system][0] in ('Lawless','Wartorn') or not VIEW['tax'][system] else f' / TAX {VIEW["tax"][system]*100:.1f}%'

    def latest_decree(self, system):
        return next((d for d in reversed(VIEW['decrees']) if d['system'] == system),None) if VIEW and VIEW.get('decrees') else None

    def announce_decrees(self, flare):
        """Council decrees as news, once each. Those made before you arrived aren't news; a solar flare holds other worlds'."""
        decrees = VIEW.get('decrees') if VIEW else None
        if not decrees: return
        if self.announced_decrees is None: self.announced_decrees = {d['id'] for d in decrees}; return
        for decree in decrees:
            if decree['id'] in self.announced_decrees: continue
            local = not self.p.deep_space and decree['system'] == self.p.system
            if flare and not local: continue
            self.announced_decrees.add(decree['id'])
            if not (self.message.startswith('Herbert: ') and self.p.herbert.get('stage') == 'guiding'):   # his instruction stays
                self.message = f'COUNCIL: {decree["text"]}.'

    def ticker_items(self, now=None):
        """The Relay's ticker: Council decrees (newest first), the STA Tally and galactic events.
        News crosses the subnet galaxy-wide; a solar flare leaves only local news."""
        now = time.time() if now is None else now
        flare = solar_flare(now)
        here = None if self.p.deep_space else self.p.system
        items = [dict(text=f'SOLAR FLARE: local news only, for about {math.ceil(flare/60)} min.',kind='flare',ref=dict(seconds=flare))] if flare else []
        decrees = (VIEW.get('decrees') or []) if VIEW else []
        items += [dict(text='COUNCIL: '+d['text'],kind='decree',ref=d) for d in reversed(decrees[-6:]) if not flare or d.get('system') == here]
        tally = VIEW.get('tally') if VIEW else None
        if tally and not flare: items += [dict(text='STA TALLY: '+point,kind='tally',ref=tally) for point in (tally.get('points') or [])]
        for event in self.station_events(now):
            if flare and event['system'] != here: continue
            items.append(dict(text=f'NEWS: {event["title"]} on {SYSTEMS[event["system"]][0]}: {event["effect"]}',kind='news',ref=event))
        return items or [dict(text=TICKER_QUIET,kind='quiet',ref=None)]

    def ticker_click(self, x, y):
        """A click on the Relay strip: open the story under it (a quiet ticker has none). True when the strip took the click."""
        if not (TICKER_Y <= y < TICKER_Y+TICKER_H): return False
        for x0,x1,item in getattr(self,'ticker_hits',[]):
            if x0 <= x < x1 and item['kind'] != 'quiet':
                self.story = item
                break
        return True

    def distance_line(self, system):
        """How far a world is from the player: light years, hyperspace fuel and whether a full tank reaches it."""
        if not self.p.deep_space and system == self.p.system: return ['You are here.']
        ly = galactic_distance(self.p.position,coordinates(system))
        fuel = self.jump_fuel_to(dict(position=coordinates(system),system=system))
        reach = '1 jump' if fuel <= FUEL_CAPACITY else 'more than one jump'
        return [f'Distance {ly:.2f} LY ({reach})',f'Jump fuel {litres(fuel)}; you hold {litres(self.p.fuel)}']

    def story_lines(self, item, now=None):
        """The text of a ticker story's window (a list of lines; empty for a quiet ticker)."""
        now = time.time() if now is None else now
        kind,ref = item['kind'],item['ref']
        if kind == 'notice': return item['text'].split('\n')
        if kind == 'flare':
            minutes = math.ceil((ref or {}).get('seconds',0)/60)
            return ['Solar flare: local news only.',f'Back in about {minutes} min.']
        if kind == 'tally':
            lines = [f'Day {ref.get("day","?")}']
            return lines+['- '+point for point in (ref.get('points') or [])]
        if kind == 'decree':
            system = ref['system']
            government = PROFILES[system][0]
            ago = max(0,now-ref['at']) if ref.get('at') is not None else None
            lines = [ref['text']+'.',f'{SYSTEMS[system][0]} ({government})']
            if ago is not None: lines.append(f'Decreed {int(ago//3600)} h {int(ago%3600//60)} min ago' if ago >= 3600 else f'Decreed {int(ago//60)} min ago')
            if VIEW and VIEW.get('tax') is not None:
                tax = 0 if government in ('Lawless','Wartorn') else VIEW['tax'][system]
                lines.append(f'Station tax now: {tax*100:.1f}%' if tax else 'Station tax now: none')
            if VIEW and VIEW.get('rate') is not None: lines.append(f'Council interest rate: {VIEW["rate"]*100:.1f}%')
            lines += self.distance_line(system)
            return lines
        if kind == 'news':
            system = ref['system']
            lines = [f'{ref["title"]} on {SYSTEMS[system][0]}',ref['effect'].capitalize()+'.']
            if ref.get('end') is not None:
                left = max(0,ref['end']-now)
                lines.append(f'Time left: {int(left//3600)} h {int(left%3600//60)} min')
            _,consume,produce,_ = economy.EVENTS[ref['kind']] if ref.get('kind') in economy.EVENTS else (None,{},{},None)
            if VIEW and VIEW.get('adjust'):
                for good in sorted(set(consume)|set(produce)):
                    lines.append(f'{GOODS[good]}: {price(system,good)} cr now, normal {round(static_price(system,good))} cr')
            else: lines.append('Prices: no market data offline.')
            lines += self.distance_line(system)
            return lines
        return []

    def close_story(self):
        story,self.story = getattr(self,'story',None),None
        client = getattr(self,'checkin',None)
        if story and story['kind'] == 'notice' and client is not None and hasattr(client,'edit'):   # seen: not again on the start screen
            client.edit(lambda state: [n.update(read=True) for n in state['notices'] if n['id'] == story['ref']['id']])

    def notices_read(self):
        """Ids of messages from Riftdogs already closed (on the start screen or here)."""
        client = getattr(self,'checkin',None)
        if client is None or not hasattr(client,'snapshot'): return set()
        return {n['id'] for n in client.snapshot()['notices'] if n['read']}

    def story_flying(self):
        return self.mode in ('flight','cruise','hyperspace')

    def story_layout(self):
        """(box, lines) for the open story. The wrapped lines are made once, when the window first draws or is hit, and
        reused (the click area and the drawing agree). The height fits the text, up to 340 docked or 380 in flight;
        past that the goods lines are cut to three plus "...and N more goods", then the tail ends in "..."."""
        flying = self.story_flying()
        item = getattr(self,'story',None)
        cache = getattr(self,'story_cache',None)
        if cache and cache[0] is item and cache[1] == flying: return cache[2],cache[3]
        w,top = (520,380) if flying else (640,340)
        lines = []
        for line in (self.story_lines(item) if item else []):
            lines += textwrap.wrap(line,(w-32)//TICKER_CHAR) or ['']
        room = (top-70)//22
        goods = [i for i,line in enumerate(lines) if ' cr now, normal ' in line]
        if len(lines) > room and len(goods) > 3:
            drop = goods[3:]
            lines = [l for i,l in enumerate(lines) if i not in drop[:]]
            lines.insert(goods[3],f'...and {len(drop)} more goods')
        if len(lines) > room: lines = lines[:room-1]+['...']
        h = max(150,min(top,56+22*len(lines)+14))
        box = (300,70,w,h) if flying else ((W-w)//2,(TICKER_Y-h)//2,w,h)
        self.story_cache = (item,flying,box,lines)
        return box,lines

    def story_box(self):
        """The window's (x, y, w, h): 640 wide and centred when docked, 520 wide and high in flight or cruise."""
        return self.story_layout()[0]

    def draw_story(self):
        item = getattr(self,'story',None)
        if not item: return
        d = self.d
        (x,y,w,h),lines = self.story_layout()
        d.fill(x,y,w,h,(6,16,26))
        d.rect(x,y,w,h,GREEN)
        heading = {'decree':'COUNCIL DECREE','tally':'STA TALLY','news':'GALACTIC NEWS','flare':'SOLAR FLARE',
                   'notice':'MESSAGE FROM RIFTDOGS'}.get(item['kind'],'THE RELAY')
        if item['kind'] == 'notice' and item['ref']['important']: d.rect(x+1,y+1,w-2,h-2,GOLD)
        d.text(x+16,y+12,heading,GOLD)
        d.rect(x+w-44,y+8,32,28,GREEN)
        d.text(x+w-37,y+11,'X',GOLD)
        d.line(x+12,y+44,x+w-12,y+44)
        for i,line in enumerate(lines): d.text(x+16,y+56+i*22,line,GREEN)

    def story_click(self, x, y):
        """Clicks while a story window is open: X or outside closes it; inside does nothing. Always consumed."""
        bx,by,w,h = self.story_box()
        if not (bx <= x < bx+w and by <= y < by+h) or (bx+w-44 <= x <= bx+w-12 and by+8 <= y <= by+36): self.close_story()

    def draw_ticker(self, now=None):
        """A scrolling strip of The Relay's headlines under the message bar."""
        d = self.d
        now = time.monotonic() if now is None else now
        if now-getattr(self,'ticker_at',-99) > 5:   # refresh the headlines every few seconds, not every frame
            self.ticker_cache,self.ticker_at = self.ticker_items(),now
        items = self.ticker_cache
        d.fill(0,TICKER_Y,W,TICKER_H,(8,20,32))
        left = 150
        right = W-(len(UNSAVED_TAG)*11+24 if self.unsaved else 0)   # the unsaved tag keeps the ticker's right end
        widths = [len(item['text']+TICKER_GAP)*TICKER_CHAR for item in items]
        total = max(1,sum(widths))
        x = left-(now*TICKER_SPEED)%total
        self.ticker_hits = []
        d.clip((left,TICKER_Y,right-left,TICKER_H))
        while x < right:
            for item,width in zip(items,widths):
                if x+width > left and x < right:
                    d.text(x,TICKER_Y+5,item['text']+TICKER_GAP,GREEN)
                    self.ticker_hits.append((max(left,int(x)),min(right,int(x+width)),item))
                x += width
        d.clip(None)
        d.text(12,TICKER_Y+5,'THE RELAY',GOLD)
        if self.unsaved: d.text(right+12,TICKER_Y+5,UNSAVED_TAG,RED)

    def announce_events(self, now):
        """Galactic news: a new event is reported once. A solar flare blocks news from other systems."""
        if self.alert: return  # an urgent warning keeps the screen; the news waits
        # While Herbert guides, his instruction keeps the message line; the news still runs on the ticker.
        guiding = self.message.startswith('Herbert: ') and self.p.herbert.get('stage') == 'guiding'
        flare = solar_flare(now)
        self.announce_decrees(flare)
        tally = VIEW.get('tally') if VIEW else None
        if tally and tally.get('points') and tally['day'] != self.announced_tally and not flare:   # over the subnet
            self.announced_tally = tally['day']
            if not guiding: self.message = 'STA TALLY: '+tally['points'][0]
        for event in self.station_events(now):
            if event['id'] in self.announced_events: continue
            local = not self.p.deep_space and event['system'] == self.p.system
            if flare and not local: continue
            self.announced_events.add(event['id'])
            if not guiding: self.message = f'NEWS: {event["title"]} on {SYSTEMS[event["system"]][0]}: {event["effect"]}.'

    def economy_report(self, system):
        reports = self.economy_reports
        if reports and 0 <= system < len(reports) and isinstance(reports[system],dict): return reports[system]
        return None

    def update_traffic(self, dt):
        """Bot traders launching from or arriving at this station, matching their real shipments."""
        if self.p.deep_space: self.traffic = []; return
        now = time.time()+self.market_offset
        here = self.p.system
        for s in self.shipments:
            if s['id'] in self.shown_shipments or len(self.traffic) >= MAX_TRAFFIC: continue
            if s['source'] == here and 0 <= now-s['depart'] < TRADER_DEPART_SECONDS-5:
                offset = [random.uniform(-60,60),random.uniform(-40,40),random.uniform(-120,-60)]
                obj = [a+b for a,b in zip(self.station,offset)]+[TRADER_HULL]
                facing,up = self.new_heading(offset)   # away from the station
                self.traffic.append(dict(shipment=s,name=s['name'],phase='depart',object=obj,leave_at=s['depart']+TRADER_DEPART_SECONDS,
                                         model=ships.trader_model(s['id']),facing=facing,up=up))
            elif s['dest'] == here and 8 < s['arrive']-now <= TRADER_INBOUND_SECONDS:
                direction = [random.uniform(-1,1),random.uniform(-.4,.4),random.uniform(-1,1)]
                length = math.sqrt(sum(v*v for v in direction)) or 1
                reach = TRADER_SPEED*(s['arrive']-now)
                obj = [c+v/length*reach for c,v in zip(self.station,direction)]+[TRADER_HULL]
                facing,up = self.new_heading([-v for v in direction])   # towards the station
                self.traffic.append(dict(shipment=s,name=s['name'],phase='inbound',object=obj,
                                         model=ships.trader_model(s['id']),facing=facing,up=up))
                self.explosions.append(dict(position=obj[:3],remaining=.8,size=.5,jump=True))
            else: continue
            self.shown_shipments.add(s['id'])
        for t in self.traffic[:]:
            obj,s = t['object'],t['shipment']
            away = [a-b for a,b in zip(obj[:3],self.station)]
            gap = math.sqrt(sum(v*v for v in away)) or 1
            if t['phase'] == 'inbound':
                if gap < 110:  # docked; the market delivers the cargo at the arrival time
                    self.remove_trader(t)
                    continue
                speed = max(25,min(220,gap/max(1,s['arrive']-now)))
                step = [-v/gap*speed*dt for v in away]
            else:
                if now >= t['leave_at']:
                    self.explosions.append(dict(position=obj[:3],remaining=.8,size=.5,jump=True))
                    self.remove_trader(t)
                    continue
                step = [v/gap*TRADER_SPEED*dt for v in away]
            for i in range(3): obj[i] += step[i]
            if 'facing' in t: self.steer_facing(t['facing'],t['up'],step,dt)

    def remove_trader(self, trader):
        self.traffic.remove(trader)
        if self.ship_target is trader['object']: self.ship_target = None

    def trader_struck(self, trader, power):
        obj,s = trader['object'],trader['shipment']
        obj[3] -= power
        lawful = not self.p.deep_space and PROFILES[self.p.system][0] not in ('Lawless','Wartorn')
        if obj[3] > 0:
            self.message = f'RADIO, trader {trader["name"]}: "Hold your fire! We are an unarmed freighter."'+(' Destroying it: 100 cr fine.' if lawful else '')
            self.radio('TRADER '+trader['name'].upper(),'urgency','Hold your fire! We are an unarmed freighter.')
            return
        self.explode(obj)
        self.remove_trader(trader)
        self.spill_cargo(obj,[s['good']]*min(s['n'],5))
        # The cargo will never reach its buyer.
        if self.market_client: self.market_client.intercept(s['id'])
        elif self.market: self.market.apply(intercepts=[s['id']])
        self.shipments = [x for x in self.shipments if x['id'] != s['id']]
        self.p.kills += 1
        if lawful: self.p.fine += 100
        self.message = f'Trader {trader["name"]} destroyed: {min(s["n"],5)} canisters of {GOODS[s["good"]].lower()} spilled.'+(' 100 cr fine.' if lawful else ' Fly slowly to scoop.')
        self.checkpoint()

    def cut_rock(self, rock, weapon):
        """Any laser breaks a rock; how much ore survives to scoop depends on how gently it cuts."""
        damage,yields = ROCK_CUTS[weapon]
        rock[3] -= damage
        if rock[3] > 0:
            left = math.ceil(rock[3]/damage)
            self.message = f'Laser hit: asteroid cracking ({left} more hit{"s" if left > 1 else ""}).'
            return
        self.asteroids.remove(rock)
        if not self.p.deep_space:
            cuts = self.p.rocks_cut[self.p.system]
            cuts.append(time.time())
            del cuts[:-ROCK_FIELD]
        good = rock[4] if len(rock) > 4 else 2
        count = random.choice(yields)
        self.fragments += [[rock[0]+offset,rock[1]+10,rock[2],good] for offset in (-18,0,18)[:count]]
        self.explode(rock,.7)
        name = GOODS[good].lower()
        if weapon == 'mining': self.message = f'Asteroid cut cleanly: {count} pieces of {name}. Scoop slowly within 260 m.'
        elif count: self.message = f'Asteroid shattered: {count} piece{"s" if count > 1 else ""} of {name} left. An Asteroid Energy Weapon keeps more.'
        else: self.message = f'Asteroid vaporised: nothing to scoop. Use an Asteroid Energy Weapon.'

    def laser_hit_depth(self, obj, kind):
        if kind == 'station':
            # The ray straight out of the nose (or the tail, in the rear view) against the station's 3D outline:
            # its hull, both ports' ends, rings, domes and fins. Shots through the open space miss.
            return stations.ray_hit(self.station_kind(),obj[:3],self.station_axis,self.station_angle,
                                    (0.,0.,-1.) if self.rear_view else (0.,0.,1.))
        point = self.project(obj)
        if point is None: return None
        sx,sy,scale = point
        angle = self.roll if self.rear_view else -self.roll
        if kind in ('ship','disabled','player','trader'):
            vertices = [(-65,10),(-20,-15),(0,-5),(20,-15),(65,10),(0,28)]
        elif kind == 'mine':
            vertices = [(math.cos(i*math.pi/4)*24,math.sin(i*math.pi/4)*24) for i in range(8)]
        else:
            vertices = [(math.cos(i*2*math.pi/7)*42*(.85+.15*(i%3)),math.sin(i*2*math.pi/7)*42) for i in range(7)]
        # Test the central laser ray against the ship's (or rock's) flat hit outline.
        x,y = (cockpit.VIEW_CENTRE[0]-sx)/scale,(cockpit.VIEW_CENTRE[1]-sy)/scale
        c,s = math.cos(angle),math.sin(angle)
        x,y = x*c+y*s,-x*s+y*c
        inside = False
        for (ax,ay),(bx,by) in zip(vertices,vertices[1:]+vertices[:1]):
            cross = (x-ax)*(by-ay)-(y-ay)*(bx-ax)
            if abs(cross)<1e-8 and min(ax,bx)-1e-8<=x<=max(ax,bx)+1e-8 and min(ay,by)-1e-8<=y<=max(ay,by)+1e-8:
                return self.camera_vector(obj)[2]
            if (ay>y) != (by>y) and x < (bx-ax)*(y-ay)/(by-ay)+ax: inside = not inside
        return self.camera_vector(obj)[2] if inside else None

    def release_mouse(self):
        for key in self.mouse_held: self.keys.discard(key)
        self.mouse_held.clear()

    def mouse_key(self, key, hold=False):
        if hold:
            self.keys.add(key)
            self.mouse_held.add(key)
        if key == ord('h') and hold: self.mouse_controls = False
        self.key(key)

    def mouse_button(self, x,y,w,label,key=None,action=None,hold=False):
        if key == 27 and action is None:
            key,action = None,self.mouse_back
        if y >= 638:
            callback = action if action is not None else lambda:self.mouse_key(key,hold)
            self.footer_actions.append((label,key,callback,hold))
            return
        d = self.d
        d.fill(x,y,w,32,(13,35,46))
        d.rect(x,y,w,32,(55,125,135))
        d.text(x+5,y+3,label,GREEN)
        callback = action if action is not None else lambda:self.mouse_key(key,hold)
        self.buttons.append((x,y,w,32,callback))

    def cockpit_button(self, x, y, w, label, action, lit=False):
        """A cockpit panel's button (30 px high), drawn where it is, wherever that is on the screen."""
        d = self.d
        d.fill(x,y,w,30,(13,35,46))
        d.rect(x,y,w,30,GOLD if lit else (55,125,135))
        d.text(x+(w-len(label)*11)//2,y+4,label,GOLD if lit else GREEN)
        self.buttons.append((x,y,w,30,action))

    def draw_action_bar(self):
        if not self.footer_actions: return
        d = self.d
        hints = {13:'Enter',27:'Esc',32:'Space',UP:'Up',DOWN:'Down',LEFT:'Left',RIGHT:'Right'}
        rows,items,width = [],[],0
        for label,key,callback,hold in self.footer_actions:
            hint = hints.get(key) or self.key_hint(key) or (chr(key).upper() if type(key) is int and 32 < key < 127 else '')
            if hint and label.endswith(' '+hint): label = label[:-len(hint)-1]
            hint_width = max(30,len(hint)*11+12) if hint else 0
            button_width = max(132,min(330,len(label)*11+24+hint_width))
            if items and width+10+button_width > BOX_W:
                rows.append(items)
                items,width = [],0
            items.append((label,hint,callback,button_width,hint_width,hold))
            width += (10 if width else 0)+button_width
        if items: rows.append(items)
        start = 674-(len(rows)-1)*36
        d.fill(25,start-6 if self.mode != 'flight' else start,BOX_W+20,710-start+6,(7,19,28))
        if self.mode != 'flight': d.line(25,start-6,35+BOX_W+10,start-6,(35,65,80))
        for row,items in enumerate(rows):
            x,y = 35,start+row*36
            for index,(label,hint,callback,w,hint_width,hold) in enumerate(items):
                back = label.lower().startswith(('return','back','cancel','decline','refuse'))
                danger = 'reset' in label.lower() or 'quit' in label.lower()
                if back and index == len(items)-1: x = max(x,35+BOX_W-w)
                primary = index == 0 and not back and not danger
                border = GOLD if primary else RED if danger else (55,95,110)
                d.fill(x,y,w,32,(15,56,61) if primary else (12,29,40))
                d.rect(x,y,w,32,border)
                d.text(x+10,y+4,label,RED if danger else GREEN)
                if hint:
                    badge = x+w-hint_width-6
                    d.fill(badge,y+5,hint_width,22,(7,19,28))
                    d.text(badge+6,y+4,hint,GOLD if primary else (145,180,190))
                self.buttons.append((x,y,w,32,callback))
                x += w+10
        if self.mode == 'flight':
            if self.p.waypoint:
                w = self.p.waypoint
                dist = galactic_distance(self.p.position,w['position'])
                d.text(245,681,f'COURSE {w["name"][:18]}  {dist:.2f} LY / T cruise',GOLD)
            elif self.p.fuel < 1:
                d.text(245,681,'LOW FUEL / Ctrl+E distress',RED)

    def mouse_row(self,x,y,w,h,action):
        self.buttons.append((x,y,w,h,action))

    def draw_mouse_ui(self):
        self.buttons = list(getattr(self,'comms_page_buttons',[])) if self.mode == 'comms' else []
        self.footer_actions = []
        d = self.d
        # The top bar: keys 1-9 on every screen, except while typing a name, note, report or code, and in prison
        # or the introduction (which wait for an answer).
        if self.mode not in ('feedback','notes','redeem','rename','choose_name','registry','prison','intro'):
            y = cockpit.TOP_BAR_Y
            for x,w,label,n in TOP_BAR:
                lit = self.mode in TOP_BAR_LIT[n]
                if n == 5:
                    unread = self.comms.unread()
                    # The button holds the label and up to three more characters: '5 COMMS 3', '5 COMMS 9+'.
                    label += '' if not unread else f' {unread}' if unread < 10 else ' 9+'
                    lit = lit or self.comms_shown()
                self.mouse_button(x,y,w,label,action=lambda n=n:self.open_screen(n))
                if lit: d.rect(x,y,w,cockpit.TOP_BAR_H,GOLD)
        # Back, where a screen has somewhere to go back to; Quit is in the 4 Menu (and Esc saves and closes).
        if self.mode not in ('market','flight','cruise','hyperspace','dead','prison'):
            x,y,w = BACK_BUTTON
            self.mouse_button(x,y,w,'Back',action=self.mouse_back)
        row_y = 674
        if self.mode == 'menu':
            for i,(label,_) in enumerate(self.menu_actions()):
                x,y = self.menu_item_position(i)
                self.mouse_button(x,y,self.MENU_ITEM_W,label,action=lambda i=i:self.choose_menu_action(i))
                if i == self.menu_selected: d.rect(x-3,y-3,self.MENU_ITEM_W+6,38,GOLD)
            self.mouse_button(35,674,1000,'Return to game',action=self.mouse_back)
        elif self.mode in ('market','outfit'):
            if self.mode == 'market':
                for i in range(len(GOODS)):
                    self.mouse_row(35,162+i*30,610,30,lambda i=i:setattr(self,'selected',i))
                labels = [('Buy',ord('b')),('Sell',ord('s'))]
            else:
                start = max(0,min(self.shop_selected-4,len(EQUIPMENT)-8))
                for i in range(start,min(start+8,len(EQUIPMENT))):
                    self.mouse_row(35,130+(i-start)*37,720,37,lambda i=i:setattr(self,'shop_selected',i))
                self.mouse_button(690,90,45,'Up',UP)
                self.mouse_button(740,90,60,'Down',DOWN)
                labels = [('Fit  B',ord('b')),('Sell  S',ord('s')),('Return to VMS' if self.outfit_return == 'vms' else 'Return to market',ord('u'))]
            for i,(label,key) in enumerate(labels): self.mouse_button(35+i*220,row_y,210,label,key)
            if self.mode == 'market':
                self.mouse_button(350,638,300,'Negotiate payout N',ord('n'))
                self.mouse_button(665,638,300,'Buy with Crymto C',ord('c'))
        elif self.mode == 'vms':
            if self.vms_return == 'market':
                for i,(label,key) in enumerate([('Buy fuel F',ord('f')),('Sell fuel K',ord('k')),('Service R',ord('r')),('Outfit U',ord('u')),('Engineer 8',ord('8')),('Licence D',ord('d')),('Launch L',ord('l'))]):
                    self.mouse_button(35+i*161,575,153,label,key)
            else:
                self.mouse_button(35,575,300,'Engineering 8',ord('8'))
                self.mouse_button(350,575,300,'Licence D',ord('d'))
            self.mouse_button(800,145,240,'Registry N',ord('n'))
            self.mouse_button(35,674,1000,'Return',action=self.mouse_back)
        elif self.mode == 'licence':
            self.licence_buttons()
        elif self.mode == 'money' and self.money_return == 'market':
            for i,(label,key) in enumerate(self.MONEY_ACTIONS):
                self.mouse_button(35+(i%2)*515,380+(i//2)*100,490,label,key)
            self.mouse_button(35,535,490,'Station jobs / earn credits  J',ord('5'))
            self.mouse_button(550,535,240,'Statement  T',ord('6'))
            self.mouse_button(800,535,240,'Reports  E',ord('e'))
            self.mouse_button(35,674,1000,'Return to market',ord('9'))
        elif self.mode == 'money':
            self.mouse_button(35,535,240,'Statement  T',ord('6'))
            self.mouse_button(290,535,240,'Reports  E',ord('e'))
            self.mouse_button(35,674,1000,'Return',ord('9'))
        elif self.mode == 'comms' and self.comms_tab == 1:
            for label,action in getattr(self,'comms_page_footer',[]): self.mouse_button(0,674,0,label,action=action)
        elif self.mode == 'reports':
            for i,label in enumerate(('Today','7 days','All time')):
                self.mouse_button(35+i*255,674,240,('> ' if i == self.report_period else '')+label,action=lambda i=i: setattr(self,'report_period',i))
            self.mouse_button(800,674,240,'Return to Money',action=self.mouse_back)
        elif self.mode == 'cargo':
            self.mouse_button(800,674,240,'Return',action=self.mouse_back)
        elif self.mode == 'trades':
            self.mouse_button(35,674,240,'Older',UP)
            self.mouse_button(290,674,240,'Newer',DOWN)
            self.mouse_button(800,674,240,'Return to Money',action=self.mouse_back)
        elif self.mode == 'redeem':
            def on(field, action=None):
                def run():
                    if field != self.pay_field: self.pay_field,self.text_selection_all = field,False
                    if action: action()
                return run
            self.buttons.append((35,245,BOX_W,60,on('code')))     # clicking a box types into it
            self.buttons.append((35,465,BOX_W,60,on('amount')))
            self.mouse_button(35,315,160,'Paste',action=on('code',lambda:self.handle_clipboard('paste')))
            self.mouse_button(210,315,160,'Copy',action=on('code',lambda:self.handle_clipboard('copy')))
            self.mouse_button(385,315,160,'Select all',action=on('code',lambda:self.handle_clipboard('select_all')))
            self.mouse_button(560,315,240,'Redeem code',action=on('code',self.submit_payment_field))
            self.mouse_button(35,535,240,'Create code',action=on('amount',self.submit_payment_field))
            if self.last_payment_code:
                self.mouse_button(290,535,240,'Copy code',action=lambda:setattr(self,'message','Code copied to clipboard.' if self.copy_payment_code(self.last_payment_code) else 'Clipboard unavailable.'))
            self.mouse_button(35,674,1000,'Return to Money',action=lambda:setattr(self,'mode','money'))
        elif self.mode == 'intro':
            if self.intro_page: self.mouse_button(35,674,300,'Previous',LEFT)
            self.mouse_button(735,674,300,'Start flying' if self.intro_page == len(self.INTRO)-1 else 'Next',13)
        elif self.mode == 'prison':
            self.mouse_button(35,674,490,'Work a shift W',ord('w'))
            self.mouse_button(550,674,490,'Bribe a guard B',ord('b'))
            self.mouse_button(35,674,200,'Quit',27,action=self.request_exit)   # saves first, like Esc
        elif self.mode == 'rename':
            self.mouse_button(35,315,160,'Paste',action=lambda:self.handle_clipboard('paste'))
            self.mouse_button(210,315,160,'Select all',action=lambda:self.handle_clipboard('select_all'))
            self.mouse_button(35,674,1000,'Save name',action=self.finish_rename)
        elif self.mode == 'choose_name':
            self.mouse_button(35,315,160,'Paste',action=lambda:self.handle_clipboard('paste'))
            self.mouse_button(210,315,160,'Select all',action=lambda:self.handle_clipboard('select_all'))
            self.mouse_button(35,674,1000,'Register name (free)',action=self.finish_choose_name)
        elif self.mode == 'registry':
            self.mouse_button(35,455,160,'Paste',action=lambda:self.handle_clipboard('paste'))
            self.mouse_button(210,455,160,'Select all',action=lambda:self.handle_clipboard('select_all'))
            self.mouse_button(35,674,1000,self.registry_button_label(),action=self.submit_registry)
        elif self.mode == 'notes':
            self.mouse_button(35,674,240,'Earlier',UP)
            self.mouse_button(290,674,240,'Later',DOWN)
            self.mouse_button(545,674,240,'Save notes',action=self.checkpoint)
            self.mouse_button(800,674,240,'Return',action=self.mouse_back)
        elif self.mode == 'trade_deal':
            self.mouse_button(35,674,490,'Accept clean-credit deal',ord('y'))
            self.mouse_button(550,674,490,'Decline',ord('n'))
        elif self.mode == 'exchange':
            for i,amount in enumerate([10,50,100,None]):
                self.mouse_button(35+i*255,594,240,'All' if amount is None else str(amount),action=lambda amount=amount:setattr(self,'exchange_amount',amount))
                if self.exchange_amount == amount: d.rect(35+i*255,594,240,28,GOLD)
            self.mouse_button(35,674,330,'Launder to credits',ord('l'))
            self.mouse_button(380,674,330,'Buy Crymto',ord('b'))
            self.mouse_button(725,674,330,'Return',ord('e'))
        elif self.mode == 'feedback':
            for i,(label,kind) in enumerate([('Bug report','bug'),('Suggestion','suggestion')]):
                self.mouse_button(35+i*240,165,225,label,action=lambda kind=kind:setattr(self,'feedback_type',kind))
                if self.feedback_type == kind: d.rect(35+i*240,165,225,28,GOLD)
            for i,(label,action) in enumerate([('Log report',self.save_feedback),('Return',self.mouse_back)]):
                self.mouse_button(35+i*520,674,505,label,action=action)
        elif self.mode == 'jobs':
            if self.p.dock_job is None:

                for i,label in enumerate(['Cargo handling','Inventory checks','Workshop assistant']):
                    self.mouse_row(40,150+i*75,BOX_W-20,55,lambda i=i:self.start_job(i))
                    self.mouse_button(40+i*345,674,330,label,ord('1')+i)
            elif self.p.dock_job['step'] < 5:
                for i in range(3):
                    self.mouse_row(45,335+i*55,990,45,lambda i=i:self.answer_job(i))
                    self.mouse_button(40+i*345,674,330,'Answer '+str(i+1),ord('1')+i)
            self.mouse_button(790,570,250,'Return to Money',ord('j'))
        elif self.mode == 'bank':
            for i in range(len(GOODS)):
                self.mouse_row(35,162+i*30,600,30,lambda i=i:setattr(self,'selected',i))
            for i,amount in enumerate([50,100,1000,None]):
                self.mouse_button(720+(i%2)*145,270+(i//2)*38,135,'All' if amount is None else str(amount)+' cr',action=lambda amount=amount:self.choose_bank_amount(amount))
            self.mouse_button(720,346,280,'Set amount' if self.bank_custom is not None else 'Custom amount',action=self.set_custom_bank_amount if self.bank_custom is not None else lambda:setattr(self,'bank_custom',''))
            for i,(label,key) in enumerate([('Deposit',ord('d')),('Withdraw',ord('w')),('Rent bay',ord('r')),('Buy bay',ord('b'))]): self.mouse_button(35+i*255,638,240,label,key)
            for i,(label,key) in enumerate([('Store 1 crate',ord('s')),('Retrieve 1 crate',ord('t')),('Return',ord('9'))]): self.mouse_button(35+i*340,674,320,label,key)
        elif self.mode == 'planet_profile':
            for i,(label,key) in enumerate([('Previous',LEFT),('Next',RIGHT),('Return to map',ord('i'))]):
                self.mouse_button(35+i*345,674,330,label,key)
        elif self.mode == 'map':
            if not self.map_input: self.mouse_button(720,590,300,'Planet profile I',ord('i'))
            labels = [('Search',ord('/'),False),('Coords',ord('c'),False),('Lock',13,False),('Hold Jump',ord('h'),True),('Cruise',ord('t'),False),('Return',ord('g'),False)]
            if self.map_input:
                labels = [('Confirm',13,False),('Erase',8,False),('Cancel',27,False)]
            for i,(label,key,hold) in enumerate(labels): self.mouse_button(35+i*166,row_y,155,label,key,hold=hold)
        elif self.mode == 'launch_warning':
            self.mouse_button(35,630,300,'Choose destination 2',ord('g'))
            for i,(label,key) in enumerate([('Buy fuel',ord('f')),('Request launch',ord('l')),('Cancel',27)]): self.mouse_button(50+i*300,row_y,280,label,key)
        elif self.mode == 'departure':
            self.mouse_button(50,row_y,300,'Launch when cleared',ord('l'))
            self.mouse_button(370,row_y,250,'Cancel',27)
        elif self.mode == 'hail':
            for i,ask in enumerate(HAIL_ASKS): self.mouse_button(35+i*200,600,190,f'Ask {ask}',ord('1')+i)
            if self.hail['counter']: self.mouse_button(635,600,200,f'Accept {self.hail["counter"]}',ord('4'))
            self.mouse_button(35,674,300,'Paid in cargo P',ord('5'))
            self.mouse_button(735,674,300,'Close channel',action=self.mouse_back)
        elif self.mode == 'distress':
            for i in range(len(self.rescue['offers'])):
                self.mouse_row(35,169+i*38,BOX_W-30,38,lambda i=i:self.rescue.update(selected=i))
            for i,(label,key) in enumerate([('Accept claim',ord('a')),('Negotiate',ord('n')),('Refuse',ord('r'))]): self.mouse_button(50+i*300,row_y,280,label,key)
        elif self.mode == 'engineering':
            for i,(label,key) in enumerate([('Train',ord('t')),('Repair self',ord('r')),('Help target',ord('h')),('Return',ord('8'))]): self.mouse_button(35+i*255,row_y,240,label,key)
        elif self.mode in ('help','updates'):
            if self.mode == 'help':
                tabs = self.help_sections()
                step = min(172,BOX_W//len(tabs))   # every tab fits across the screen
                for i,(title,_) in enumerate(tabs):
                    self.mouse_button(35+i*step,137,step-7,title,action=lambda i=i:setattr(self,'help_page',i))
                    if i == self.help_page: self.d.rect(35+i*step,137,step-7,28,GOLD)
            self.mouse_button(40,row_y,160,'Return',ord('1') if self.mode == 'help' else ord('2'))
        elif self.mode == 'cruise':
            # In the canopy, under the cruise's progress bar.
            left,top,_,_ = cockpit.VIEW
            for i,(label,key) in enumerate([('Cancel cruise',ord('t')),('Navigation',ord('g')),('Distress',ord('6'))]):
                hint = self.key_hint(key)
                self.mouse_button(left+26+i*205,top+350,190,(label+'  '+hint if hint else label)[:16],key)
        elif self.mode == 'dead':
            self.mouse_button(50,row_y,350,'Recover starter ship',ord('r'))
            self.mouse_button(440,row_y,300,'New pilot / reset',ord('n'))
            self.mouse_button(780,row_y,200,'Quit',27,action=self.request_exit)   # saves first, like Esc
        if self.mode == 'flight':
            # The flight controls toggle sits under the ship's outline; RNG on the radar's heading.
            x,y,w,h = cockpit.SHIP_ICON
            # The alarm switch (Kenton, 2026-11-29): lit while the alarm can sound; the same setting as 4 Menu's.
            self.cockpit_button(x+8,y+106,w-16,'Alarm ON  A' if self.alarm_sound else 'Alarm OFF  A',self.toggle_alarm_sound,self.alarm_sound)
            self.cockpit_button(x+8,y+140,w-16,'Controls',lambda:setattr(self,'mouse_controls',not self.mouse_controls),self.mouse_controls)
            if 'lrscan' in self.p.equipment:
                x,y,w,h = cockpit.RADAR
                self.cockpit_button(x+w-54,y+3,50,'RNG',self.toggle_radar_range)
        if self.mode == 'flight' and self.mouse_controls:
            groups=[('Flight', [('Thrust W',ord('w'),True),('Brake S',ord('s'),True),('Fire Spc',32,True),('Roll L',LEFT,True),('Pitch Up',UP,True),('Roll R',RIGHT,True),('Yaw Q',ord('q'),True),('Pitch Dn',DOWN,True),('Yaw E',ord('e'),True)]),
                ('Nav',[('Nav 1',ord('g'),False),('Hold jump',ord('h'),True),('Cruise',ord('t'),False),('Station',ord('d'),False),('Planet',ord('p'),False),('Rocks',ord('a'),False),('Sun',ord('j'),False),('Scoop',ord('o'),False),('Guide ON' if self.course_assist else 'Guide',ord('y'),False)]),
                ('Combat',[('Fire',32,True),('View F',ord('4'),False),('Laser',ord('v'),False),('Missile',ord('m'),False),('Mine',ord('b'),False),('Jammer',ord('z'),False),('Cloak',ord('k'),False),('Target',ord('5'),False)]),
                ('Safety',[('Pay fine R' if self.can_settle() and not self.surrendering else 'Surrender R' if not self.p.deep_space and self.station_hostilities[self.p.system] and self.arrest_pending() and not self.surrendering else 'Radio R',ord('7'),False),('Hail N',ord('n'),False),('Autopilot',ord('c'),False),('Skills',ord('8'),False),('Distress',ord('6'),False),('Fine ON' if self.fine_control else 'Fine ^F',ord('i'),False)])]
            # In the canopy's lower half, between the crosshair and the readout rows, clear of the side panels.
            ox,oy,ow,oh = CONTROLS_PANEL
            d.fill(ox,oy,ow,oh,(5,16,27));d.rect(ox,oy,ow,oh,GREEN)
            d.text(ox+350,oy+8,'FLIGHT CONTROLS',GOLD)
            for i,(title,_) in enumerate(groups):
                self.mouse_button(ox+10+i*82,oy+4,78,title,action=lambda i=i:setattr(self,'action_tab',i))
                if i == self.action_tab: d.rect(ox+10+i*82,oy+4,78,28,GOLD)
            for i,(label,key,hold) in enumerate(groups[self.action_tab][1]): self.mouse_button(ox+10+(i%5)*110,oy+40+(i//5)*36,105,label,key,hold=hold)
            d.text(ox+10,oy+110,'Hold movement / fire buttons.',(130,175,185))

        self.draw_action_bar()

    def mouse_fullscreen(self):
        self.d.is_fullscreen = not self.d.is_fullscreen
        self.d.fullscreen(self.d.win,0x1001 if self.d.is_fullscreen else 0)

    def mouse_back(self):
        """Navigate back independently of the Escape emergency close shortcut."""
        if self.mode == 'map' and self.map_input:
            self.map_input = None
            return
        if self.mode == 'intro':
            self.finish_intro()
            return
        if self.mode == 'distress':
            self.rescue = None
            self.mode = 'flight'
            self.message = 'Recovery declined. Nothing paid.'
        else:
            returns = {'map':'map_return','help':'help_return','updates':'update_return',
                       'menu':'menu_return','notes':'notes_return','rename':'rename_return','choose_name':'choose_name_return','intro':'intro_return','feedback':'feedback_return',
                       'money':'money_return','vms':'vms_return','outfit':'outfit_return',
                       'engineering':'engineering_return','cargo':'cargo_return','launch_warning':'launch_return','comms':'comms_return'}
            fixed = {'licence':'vms','registry':'vms','planet_profile':'map','redeem':'money','bank':'money','jobs':'money','trades':'money','reports':'money','hail':'flight',
                     'exchange':'money','trade_deal':'market','departure':'market'}
            if self.mode in returns: self.mode = getattr(self,returns[self.mode],'market')
            elif self.mode in fixed: self.mode = fixed[self.mode]
            else:
                self.request_exit()
                return
        self.keys.clear()
        self.release_mouse()
        self.checkpoint()

    def help_sections(self):
        return [
            ('Keys',[
                ('Screens: top bar','1 to 9','1 Nav, 2 VMS, 3 Money, 4 Menu, 5 Comms, 6 Logs, 7 Cargo, 8 Engineering, 9 Help. 0 Home. Again: back.'),
                ('Actions','B buy, S sell, D dock...','Letters act on the current screen. Buttons show their keys.'),
                ('Middle screen','[ ]  AND  \\','[ ] turn pages. \\ jumps to the red (lit) page.'),
                ('Rarer controls','CTRL + letter (^)','Ctrl+0 feedback, Ctrl+N note, Ctrl+M full screen. Flight: Ctrl+P/S/R/U beacons, Ctrl+F fine steering, Ctrl+E distress, Ctrl+L radar.'),
                ('Back, close, quit','BACKSPACE / ESC','Backspace: back. Esc: save and close. Quit: 4 Menu.'),
                ('Relay ticker','CLICK A STORY','Sovereign Trade Assembly (STA) news. Click a story for details.')]),
            ('Quick start',[
                ('First trade','B / S','Buy food on Halvora. Sell at an industrial port, e.g. Corvant.'),
                ('Herbert','5 / Ctrl+H','An old hauler who guides your first trip. Call him in your first three trips.'),
                ('Mouse flight controls','Controls button','Under the ship outline in the cockpit.'),
                ('Plan a trip','1 / ENTER','Nav: pick a planet or coordinate, check fuel, lock course.'),
                ('Leaving the station','L','Request clearance, wait, launch. Read fuel warnings.'),
                ('Keep a reserve','2 then F / R','Docked, in VMS: F fuel, R service. Cargo adds inertia.')]),
            ('Flight',[
                ('Throttle and braking','HOLD W / S','W speeds up. S brakes, then reverses. Heavy cargo stops slower.'),
                ('Fine steering','CTRL+F + ARROWS','20% roll, pitch and rudder. Mouse toggle: Safety tab.'),
                ('Steering','ARROWS + Q / E','LEFT/RIGHT roll, UP/DOWN pitch. Roll, then pull up to turn. Q/E turn flat.'),
                ('Look behind','F','Rear view; course unchanged. Firing needs a rear laser.'),
                ('Local navigation','CTRL + S / P / R / U','Select station, planet, rocks or sun. Gold arrows show the way.'),
                ('Pick up ore','O','Fit an ECS. Below the nose, within 260m, speed 50 or less: 2 s a crate. Cut rocks regrow in 30 min.')]),
            ('Nav',[
                ('Navigation','1','Click a planet or point. Profiles show coordinates and services.'),
                ('Search and lock','/  C  ENTER','Search names or enter coordinates, then lock. Map clicks lock too.'),
                ('Fast travel','HOLD H','Hold 3 seconds to jump. Release to cancel.'),
                ('Economical travel','T','Cruise: less fuel, more time. T stops where you are.'),
                ('Scanner targets','CLICK / TAB','Select a ship; pink markers track it. Edge arrows: off-screen contacts.'),
                ('Approach guidance','Y OR CTRL+G','Centres you on a local target ahead. You set speed and roll. Arrows cancel.')]),
            ('Combat',[
                ('Laser fire','HOLD SPACE','Fires this view\'s laser. X silences the alarm; A turns it on or off.'),
                ('Choose a laser','V','Cycles through the lasers you own.'),
                ('Missiles','M','Fires an AGM at the hostile.'),
                ('Proximity mines','L','Lays a mine astern. Arms in 1.5 s; the blast can hit you.'),
                ('Electronic defence','J / K','Jammer disrupts targeting. Cloak burns fuel; firing reveals you.'),
                ('Collision danger','KEEP CLEAR','A fast impact damages both ships.')]),
            ('Safety',[
                ('Docking radio','R','Request clearance before entry. Wanted pilots may be refused.'),
                ('Manual docking','EITHER PORT, LOW SPEED','Dock at either port, within 30° of its axis, speed 1–25, centred in the slot.'),
                ('Automatic docking','D','Autopilot docks you from anywhere in a system, or after a jump if left on. Off under attack.'),
                ('Emergency rescue','CTRL+E','Nearby stations claim 25%; distant salvagers negotiate.'),
                ('Communicator','5 / CTRL+5','Flight: 5 Comms page, ENTER types. Docked: 5 side panel. Ctrl+5: full page, Distress tab.'),
                ('Field engineering','8','Repair your ship or a disabled one. Training helps. Fails wait 30m, 60m, 120m…')]),
            ('Station',[
                ('Market','UP/DOWN  B / S','Click goods or use arrows. Buy and sell prices differ; stock is finite.'),
                ('Outfitting','U','Modules and ammo. Stock depends on mech level.'),
                ('Fuel and service','2 then F / R','Fuel is separate. Service repairs damage and wear.'),
                ('Bank and cargo bays','3 then B','Deposit money, store cargo, rent 40 crates or buy 100 crates of station space.'),
                ('Earn fuel money','3 then J','Dockside shifts pay 15-40 credits. Workshop shifts train engineering.'),
                ('Payment codes','3 then R','Online, docked: pay a pilot by code (1% fee), or redeem one.')]),
            ('Licence',[
                ('Trade Dog Licence','VMS then D','Skills score as you fly. Pass Varga\'s check flight online pilots are issued a card with a QR code. Herbert retires once you\'re licensed.'),
                ('STA registry','VMS then N','Your pilot number is your identity. First name free; renames 500 cr, weekly, docked.')])]

    def draw_help(self):
        d=self.d
        sections=self.help_sections()
        self.help_page %= len(sections)
        title,cards=sections[self.help_page]
        d.text(35,78,'PILOT HANDBOOK / '+title.upper(),GOLD)
        d.text(35,105,'Click a tab or LEFT / RIGHT. 9 or Return: back.')
        for i,(heading,keys,description) in enumerate(cards):
            w=(BOX_W-20)//2   # two columns of cards across the content area
            x,y=35+(i%2)*(w+20),180+(i//2)*150
            d.fill(x,y,w,130,(7,23,33));d.rect(x,y,w,130,(35,90,105))
            d.text(x+15,y+10,heading,GREEN)
            d.text(x+15,y+38,keys,GOLD)
            for line_index,line in enumerate(textwrap.wrap(description,(w-30)//11)[:3]): d.text(x+15,y+67+line_index*20,line,(160,200,205))

    def draw(self):
        d,p = self.d,self.p
        d.color(d.r,*SPACE,255)
        d.clear(d.r)
        d.text(cockpit.TITLE_X,2,cockpit.TITLE,GREEN)   # RIFTDOGS ALPHA, stacked: the bar has no room for it on one line
        d.text(cockpit.TITLE_X,24,'ALPHA',GOLD)
        self.draw_ticker()
        location = 'In transit' if self.mode == 'hyperspace' else 'Deep space' if p.deep_space or self.mode == 'cruise' else SYSTEMS[p.system][0]
        economy = '' if p.deep_space or self.mode in ('cruise','hyperspace') else f' / {SYSTEMS[p.system][1]} M{TECH[p.system]}'
        # The top bar's right end: system, economy and mech level (M5), then credits, Crymto and kills (26 characters a line).
        left,top,width,_ = cockpit.CONTENT
        room = (left+width-cockpit.STATUS_X)//cockpit.CHAR_W
        d.text(cockpit.STATUS_X,2,(location+economy)[:room],GOLD)
        d.text(cockpit.STATUS_X,24,credits_line(p.credits,p.crymto,p.kills,room))
        d.line(left,top-2,left+width,top-2)
        # One locked snapshot of the comms log a frame, for the page, the panel and the strip.
        view = self.comms.view() if self.mode in COMMS_STRIP_MODES or self.mode == 'comms' else None
        self.frame_view = view   # the Comms page draws from it too
        if self.mode == 'vms':
            self.draw_vms()
        elif self.mode == 'menu':
            self.draw_menu()
        elif self.mode == 'money':
            self.draw_money()
        elif self.mode == 'notes':
            self.draw_notepad()
        elif self.mode == 'intro':
            self.draw_intro()
        elif self.mode == 'trades':
            self.draw_trades()
        elif self.mode == 'cargo':
            self.draw_cargo()
        elif self.mode == 'reports':
            self.draw_reports()
        elif self.mode == 'prison':
            self.draw_prison()
        elif self.mode == 'rename':
            d.text(35,85,'MENU / SKIPPER NAME',GOLD)
            d.text(45,180,'Up to 24 characters. ENTER or Save name.')
            d.rect(35,245,BOX_W,60,GREEN)
            if self.text_selection_all and self.text_selection_mode == 'rename': d.fill(40,250,max(20,len(p.name)*11+20),42,(20,65,70))
            self.text_cursor(45,265,p.name)
            remote = getattr(self,'remote_save',None)
            if remote and remote.player_name: d.text(45,360,f'Other pilots see your account name: {remote.player_name}.')
            d.text(45,415,'ESC saves and closes.')
        elif self.mode == 'choose_name':
            card = self.pilot_card or {}
            d.text(35,85,'STA REGISTRY / SKIPPER NAME',GOLD)
            d.text(45,180,f'The name other pilots see. Until then: Pilot {card.get("number","")}.')
            d.rect(35,245,BOX_W,60,GREEN)
            if self.text_selection_all and self.text_selection_mode == 'choose_name': d.fill(40,250,max(20,len(self.choose_name_text)*11+20),42,(20,65,70))
            self.text_cursor(45,265,self.choose_name_text)
            d.text(45,360,f'Up to {names.MAX_LEN} letters, numbers, spaces, - or \'. First name free.')
            d.text(45,415,'ENTER registers. ESC saves and closes.')
        elif self.mode == 'registry':
            self.draw_registry()
        elif self.mode == 'redeem':
            self.draw_payment_codes()
        elif self.mode == 'trade_deal':
            good = self.deal_good
            dirty = self.trade_quote(good,False)
            clean = dirty*85//100
            d.text(35,85,'NEGOTIATE CLEAN PAYMENT',GOLD)
            d.text(45,180,f'Buyer offers {clean} clean credits for 1 crate of {GOODS[good]}.')
            d.text(45,240,f'Normal sale: {dirty} Crymto. 15% discount.')
            d.text(45,300,'Y accepts and sells one crate. N declines without selling.')
            d.text(45,360,'Crymto survives ship loss; ship credits do not.')
        elif self.mode == 'exchange':
            self.draw_exchange()
        elif self.mode == 'feedback':
            self.draw_feedback()
        elif self.mode == 'jobs':
            self.draw_jobs()
        elif self.mode == 'engineering':
            self.draw_engineering()
        elif self.mode == 'licence':
            self.draw_licence()
        elif self.mode == 'departure':
            d.text(80,150,'STATION TRAFFIC CONTROL',GOLD)
            d.text(80,220,f'Requesting departure: {self.departure_remaining:.1f}s' if self.departure_remaining else 'Departure clearance GRANTED.')
            d.text(80,290,'L launches when cleared. Cancel stays docked.')
            d.text(80,345,f'Breakdown risk: {self.breakdown_risk(True)*100:.1f}%. R services.')
        elif self.mode == 'launch_warning':
            self.draw_launch_warning()
        elif self.mode == 'distress':
            self.draw_distress()
        elif self.mode == 'hail':
            self.draw_hail()
        elif self.mode == 'comms':
            self.draw_comms_page(view)
        elif self.mode == 'hyperspace':
            self.draw_hyperspace()
            self.draw_cockpit()
        elif self.mode == 'help':
            self.draw_help()
        elif self.mode == 'updates':
            latest = self.updates.latest
            lines = [GAME_NAME.upper()+' / UPDATES',f'Installed version: {VERSION}',
                'New release: '+latest if latest else ('Up to date.' if self.updates.checked else 'Not checked (offline, disabled or pending).'),
                '', 'New releases are offered at launch:',
                'Enter installs and restarts; Esc plays this version.',
                *platforms.manual_update_hint().split('\n'),
                'Release notes: github.com/womb4t/riftdogs/releases',
                '', 'Failed updates: see update.log.',
                'No checks: --no-update-check.', '', 'BACKSPACE back. ESC saves and closes.']
            required = getattr(self,'update_required',None)
            if required: lines[3] = required[:90]
            for i,line in enumerate(lines): d.text(30,80+i*31,line,GOLD if i==2 or (required and i==3) else GREEN)
        elif self.mode in ('market','outfit'):
            if self.mode == 'market':
                d.text(35,85,'ORBITAL EXCHANGE / '+SYSTEMS[p.system][1].upper()+self.tax_label(p.system))
                for x,label in [(35,'COMMODITY'),(270,'BUY'),(340,'SELL'),(415,'STOCK'),(495,'HOLD'),(565,'BEST SALE   +/crate')]:
                    d.text(x,130,label)
                flare = solar_flare()
                for i,g in enumerate(GOODS):
                    color = GOLD if i == self.selected else GREEN
                    d.text(35,170+i*30,('> ' if i == self.selected else '  ')+g+(' *' if i in ILLEGAL else ''),color)
                    report = self.economy_report(p.system)
                    for x,value in [(270,self.trade_quote(i,True)),(340,self.trade_quote(i,False)),(415,p.stock[p.system][i]),(495,p.cargo[i])]:
                        tint = color
                        if x == 415 and report and i in report.get('wanted',()): tint = WANTED_COLOR
                        elif x == 415 and report and i in report.get('surplus',()): tint = SURPLUS_COLOR
                        d.text(x,170+i*30,str(value),tint)
                    best = self.best_sale_in_range(i)
                    if flare:
                        d.text(565,170+i*30,static(random.randint(3,11)),(200,90,70) if random.random() < .3 else (120,140,150))
                    elif best:
                        price,system = best
                        margin = price-self.trade_quote(i,True)
                        d.text(565,170+i*30,f'{price:>3} {SYSTEMS[system][0][:7]:<7} {margin:+d}',(120,220,140) if margin > 0 else (200,120,110))
                    else: d.text(565,170+i*30,'-',(120,140,150))
                d.text(35,470,'* Contraband: illegal here, paid in Crymto (CYM).')
                # Kept short so they stay clear of the Commander Status panel on the right.
                if flare:
                    d.text(35,500,f'SOLAR FLARE: no signal. Comms back in about {math.ceil(flare/60)} min.',(220,110,80))
                else: d.text(35,500,'BEST SALE: best known price within a full tank; +/crate is profit a crate.',(135,175,185))
                line = self.economy_line(p.system)
                d.text(35,525,line,WANTED_COLOR if line.split(':')[0].isupper() else (135,175,185))
                d.text(500,590,'STOCK:',(135,175,185)); d.text(575,590,'wanted',WANTED_COLOR); d.text(655,590,'surplus',SURPLUS_COLOR)
            else:
                d.text(35,85,f'SHIP OUTFITTING / LOCAL MECH LEVEL {TECH[p.system]} / U market')
                start = max(0,min(self.shop_selected-4,len(EQUIPMENT)-8))
                for i in range(start,min(start+8,len(EQUIPMENT))):
                    key,label,cost,tech,desc = EQUIPMENT[i]
                    state = f'FITTED, SELLS {p.resale_value(i)}' if key in p.equipment else f'NEEDS MECH {tech}' if tech>TECH[p.system] else 'AVAILABLE'
                    if key in ('missile','mine'): state += f' / {p.missiles}/{MAX_MISSILES} ABOARD' if key == 'missile' else f' / {p.mines}/{MAX_MINES} ABOARD'
                    d.text(35,135+(i-start)*37,f'{">" if i==self.shop_selected else " "} {label:<34} {cost:>4} cr  {state}',GOLD if i==self.shop_selected else GREEN)
                d.text(35,455,EQUIPMENT[self.shop_selected][4],GOLD)
                item,label,cost,required,_ = EQUIPMENT[self.shop_selected]
                d.text(35,490,f'Selected: {label} / needs mech level {required} / local mech level {TECH[p.system]}',GOLD if required <= TECH[p.system] else RED)
                d.text(35,520,'B or ENTER buys; S sells for half price.')
                d.text(35,545,'The burst laser is built in: not for sale.',(135,175,185))
            wanted = self.wanted_level()
            for i,t in enumerate([] if self.comms_shown() else ['SKIPPER STATUS',f'Skpr  {self.commander_name()[:16]}',f'Rank  {p.rank}',f'Wanted {"*"*wanted}{"-"*(5-wanted)} {wanted}/5',f'Cargo {sum(p.cargo)}/{crates(p.capacity)}',f'Pods  {POD_COUNT} × {crates(EXTENDED_POD_TONNES if "cargo" in p.equipment else POD_TONNES)}',f'Fuel  {tank_short(p.fuel)}',f'Hull  {p.hull:.0f}%',f'Refill {p.fuel_cost()} cr',f'Service {p.service_cost()} cr',f'Mines {p.mines}/{MAX_MINES}',f'Fine {p.fine} cr',f'Wear {p.maintenance:.0f}%',f'Eng. {p.engineering_level}/5']): d.text(STATUS_PANEL_X,130+i*STATUS_ROW,t,RED if i == 3 and wanted else GREEN)
            if p.edited and not self.comms_shown(): d.text(STATUS_PANEL_X,130+14*STATUS_ROW,'This save was edited',RED); d.text(STATUS_PANEL_X,130+15*STATUS_ROW,'outside the game.',RED)
            if self.mode == 'market' and p.charter: d.text(35,562,f'NEWCOMER CHARTER: +50% on sale profit here (max {CHARTER_CAP} cr a crate) to Operator.',(120,220,140))
            elif self.mode == 'market': d.text(35,562,'Ship services and engineering: 2 VMS.')
            d.text(35,590,'3 Money / station jobs   2 VMS   1 Nav')
        elif self.mode == 'planet_profile':
            self.draw_planet_profile()
        elif self.mode == 'map':
            self.draw_map()
        elif self.mode == 'cruise':
            self.draw_cruise()
            self.draw_cockpit()
        elif self.mode == 'bank':
            self.draw_bank()
        elif self.mode == 'dead':
            d.text(350,250,'SHIP DESTROYED',RED)
            d.text(80,300,'R: starter ship, up to 100 bank credits. Everything aboard is lost.')
            d.text(80,340,'Bank and stored cargo survive. N: new pilot, resets ALL assets.')
            d.text(80,380,'ESC quits. Quitting cannot restore the old ship.')
        else:
            self.draw_flight()
        self.draw_alert()
        self.draw_mouse_ui()
        if self.mode in COCKPIT_MODES: self.buttons += self.middle_buttons+self.mode_buttons   # the middle screen's, drawn above
        self.draw_story()
        notice = 'Update '+self.updates.latest+' available - 2' if self.updates.latest else self.message
        shown = self.comms_panel_open()
        strip = view['strip'] if view and self.mode in COMMS_STRIP_MODES else []
        if self.mode in COCKPIT_MODES:
            # The cockpit's rows: the status line (whose right part a live comms strip takes), then the message
            # line at full width (the side panel is never drawn here).
            right = cockpit.CONTENT[0]+cockpit.CONTENT[2]
            self.draw_status_line(COCKPIT_STRIP_X-22 if strip else None)
            for i,line in enumerate(self.message_rows(notice,(right-28)//11)): d.text(28,cockpit.MESSAGE_Y+i*MESSAGE_ROW,line,GOLD)
            if strip: self.draw_comms_strip(strip,right,COCKPIT_STRIP_X,cockpit.STATUS_Y)
        else:
            d.line(cockpit.CONTENT[0],710,cockpit.CONTENT[0]+cockpit.CONTENT[2],710)
            d.text(28,714 if strip else 725,notice[:69 if shown else 94],GOLD)
            if strip: self.draw_comms_strip(strip,COMMS_PANEL[0]-10 if shown else W)
        if shown: self.draw_comms_panel(view)
        self.draw_herbert()
        self.frame_view = None
        d.present(d.r)

    def status_items(self):
        """The cockpit's status line, as (text, colour, priority) pieces; the lowest priority goes first when short
        of room."""
        p = self.p
        laser = ('REAR '+LASER_STRIP[p.rear_laser] if 'rear' in p.equipment else 'REAR UNARMED') if self.rear_view else LASER_STRIP[p.laser]
        # In flight the speed is in the canopy (draw_view), where the pilot is looking.
        items = [] if self.mode == 'flight' else [(f'SPEED {self.speed:.0f}',GREEN,9)]
        items += [(f'FUEL {kilolitres(p.fuel)} L, {jump_range(p.fuel):.1f} LY'+(' LOW' if p.fuel < 1 else ''),RED if p.fuel < 1 else GREEN,9),
                 (laser,GREEN,9),(f'AGM {p.missiles}',GREEN,8),(f'MINES {p.mines}',GREEN,5)]
        if self.cloaked or self.jamming: items.append(('CLOAKED' if self.cloaked else 'JAMMING',GOLD,7))
        if self.mode == 'flight' and self.in_patrol_zone(): items.append(('PATROL ZONE',GOLD,4))
        if p.waypoint:
            w = p.waypoint
            items.append((f'COURSE {w["name"][:14]} {galactic_distance(p.position,w["position"]):.2f} LY / T cruise',GOLD,6))
        if p.fuel < 1 and not p.waypoint: items.append(('Buy fuel / skim the sun; Ctrl+E distress',RED,7))
        else: items.append(('Ctrl+E distress',DIM,3))
        if self.mode == 'flight': items.append(('F rear view',DIM,1))
        items.append(('[ ] pages',DIM,2))
        if self.tutor.can_call(): items.append(('Ctrl+H Herbert',DIM,6))
        return items

    @staticmethod
    def message_rows(text, width):
        """The ship's message, word-wrapped onto at most two rows of width characters; past that it ends in an ellipsis."""
        rows = textwrap.wrap(text,width) or ['']
        if len(rows) > 2:
            rows = [rows[0],rows[1][:width-1].rstrip()+'\u2026']
        return rows

    def draw_status_line(self, right=None):
        """The status pieces that fit between the content's left edge and right (default its right edge)."""
        items = self.status_items()
        left = cockpit.CONTENT[0]
        room = ((right or left+cockpit.CONTENT[2])-left)//11
        while len(items) > 1 and sum(len(t) for t,_,_ in items)+2*(len(items)-1) > room:
            items.remove(min(items,key=lambda item:item[2]))
        x = cockpit.CONTENT[0]
        for text,color,_ in items:
            self.d.text(x,cockpit.STATUS_Y,text,color)
            x += (len(text)+2)*11

    def draw_flight(self):
        self.draw_view()
        self.draw_cockpit()

    def view_label(self, text, x, y, color):
        """A label in the forward view, kept inside the canopy (a character is 11 px wide)."""
        left,top,width,height = cockpit.VIEW
        self.d.text(max(left+6,min(left+width-6-len(text)*11,x)),max(top+24,min(top+height-50,y)),text,color)

    def draw_view(self):
        """The forward (or rear) view inside the canopy: the 3D scene, the struts, markers and the overlays."""
        d,p = self.d,self.p
        left,top,width,height = cockpit.VIEW
        right,bottom = left+width,top+height
        cx,cy = cockpit.VIEW_CENTRE
        # Clip the 3D view so near objects do not overwrite cockpit instruments.
        clip = bind(d.sdl,'SDL_RenderSetClipRect',C.c_int,[C.c_void_p,C.c_void_p])
        clip(d.r,(C.c_int*4)(*cockpit.VIEW))
        for star in self.stars:
            point = self.project(star)
            if point:
                x,y,_ = point
                d.line(x,y,x+1,y+1,(100,135,150))
        self.view_labels = []
        depth = (lambda o: -o[2]) if self.rear_view else (lambda o: o[2])
        scene = [(depth(self.sun),self.sun,'sun')]
        if not p.deep_space:
            scene.append((depth(self.planet),self.planet,'planet'))
            ports = stations.ports(self.station,self.station_axis)
            middle = [(a+b)/2 for a,b in zip(ports['A']['position'],ports['B']['position'])]
            scene.append((min(depth(ports['A']['position']),depth(ports['B']['position']),depth(middle)),self.station,'station'))
        scene += [(depth(m),m,'mine') for m in self.mine_objects]
        scene += [(depth(r),r,'asteroid') for r in self.asteroids]
        scene += [(depth(f),f,'ore') for f in self.fragments]
        # Ships carry (model, facing, up); one without them flies the placeholder heading: away from you, upright.
        ahead,upright = (0.,0.,1.),(0.,-1.,0.)
        for player in self.other_players.values():
            scene.append((depth(player['object']),player['object'],'player',ships.PILOT,player.get('facing') or ahead,player.get('up') or upright))
            projected = self.project(player['object'])
            if projected: self.view_labels.append((player['name'],projected[0]-60,projected[1]-35,(140,185,255)))
        for t in self.traffic:
            scene.append((depth(t['object']),t['object'],'trader',t.get('model') or ships.trader_model((t.get('shipment') or {}).get('id')),
                          t.get('facing') or ahead,t.get('up') or upright))
        if self.enemy:
            scene.append((depth(self.enemy),self.enemy,self.enemy_kind,self.enemy_model or (ships.POLICE if self.enemy_kind == 'police' else ships.PILOT),
                          self.enemy_facing or ahead,self.enemy_up or upright))
        if self.disabled_ship:
            ship = self.disabled_ship
            scene.append((depth(ship['object']),ship['object'],'disabled',ship.get('model') or ships.PILOT,ship.get('facing') or ahead,ship.get('up') or upright))
        for item in sorted(scene,key=lambda item:-item[0]):
            if len(item) == 6: self.draw_ship(*item[1:])
            elif len(item) == 4: self.draw_ship(item[1],item[2],item[3],ahead,upright)
            else: self.object(item[1],item[2])
        for label in self.view_labels: self.view_label(*label)
        for m in self.missiles_in_flight:
            point = self.project(m['position'])
            if point:
                x,y,_ = point
                d.line(x-6,y,x+6,y,(255,240,160)); d.line(x,y-6,x,y+6,(255,240,160))
                d.line(x,y,x+(cx-x)*.15,y+(bottom+5-y)*.15,GOLD)
        for e in self.explosions:
            point = self.project(e['position'])
            if point:
                x,y,scale = point
                grow = (1-e['remaining']/.8)*e['size']
                radius = max(6,(30+170*grow)*max(scale,.05))
                color = (170,215,255) if e.get('jump') else (255,220,120) if e['remaining'] > .4 else (230,110,60)
                for i in range(12):
                    a = i*math.pi/6
                    d.line(x+math.cos(a)*radius*.3,y+math.sin(a)*radius*.3,x+math.cos(a)*radius,y+math.sin(a)*radius,color)
        if self.laser_flash:
            color = GOLD if (p.rear_laser if self.rear_view else p.laser) == 'mining' else RED
            d.line(cx-260,bottom,cx,cy,color)
            d.line(cx+260,bottom,cx,cy,color)
        shot = self.enemy_shot
        shot_color = None
        if shot:
            shot_color = GOLD if shot['kind'] == 'station' else RED if shot['kind'] == 'pirate' else (120,170,255)
            origin = self.project(shot['position'])
            if origin:
                x,y,_ = origin
                d.line(x,y,cx,cy,shot_color)
                d.line(x+2,y,cx+2,cy,shot_color)
                d.rect(x-6,y-6,12,12,shot_color)
        d.line(cx-20,cy,cx-8,cy); d.line(cx+8,cy,cx+20,cy)
        d.line(cx,cy-20,cx,cy-8); d.line(cx,cy+8,cx,cy+20)
        clip(d.r,None)
        self.draw_canopy()
        if shot and not self.project(shot['position']): self.draw_marker(shot['position'],'INCOMING FIRE',shot_color)
        target,label = self.active_navigation()
        if target is not None: self.draw_marker(target,label,GOLD)
        if self.ship_target is not self.enemy and (not self.disabled_ship or self.ship_target is not self.disabled_ship['object']) and not self.player_label(self.ship_target): self.ship_target = None
        if self.ship_target is not None: self.draw_marker(self.ship_target,self.player_label(self.ship_target) or ('DISABLED SHIP' if self.disabled_ship and self.ship_target is self.disabled_ship['object'] else 'TARGET '+self.enemy_kind.upper()),(255,100,180))
        room = (width-24)//11
        d.text(left+12,top+6,'REAR VIEW' if self.rear_view else 'FORWARD VIEW',GOLD)
        if getattr(self,'presence',None):
            text = f'PLAYERS NEARBY {len(self.other_players)} / PvP off'
            d.text(cx-len(text)*11//2,top+6,text,(140,185,255))
        if self.nav == 'course' and p.waypoint and galactic_distance(p.position,p.waypoint['position']) > .001:
            distance = f'{galactic_distance(p.position,p.waypoint["position"]):.2f} LY'
        else: distance = self.range_text(math.sqrt(sum(v*v for v in target[:3]))) if target is not None else ''
        d.text(right-12-len(distance)*11,top+6,distance,DIM)
        labels = self.fault_labels()
        if labels: d.text(left+12,top+28,damage_line(labels,room),RED)
        if self.flash: d.rect(left+1,top+1,width-2,height-2,RED)
        if self.alarm:
            bright = int(time.monotonic()*3)%2 == 0
            # Under the DAMAGE row (top+28), not over it.
            d.fill(cx-188,top+54,376,32,RED if bright else (90,20,24))
            d.text(cx-178,top+59,f'ALARM: {self.alarm}'[:23],(255,240,230))
            d.text(cx+80,top+59,'X silence',(255,240,230))
        # The canopy's bottom rows: the beacon (or course) on the left, docking and guidance on the right.
        obj = target if target is not None else [0.,0.,0.]
        c,s = math.cos(self.roll),math.sin(self.roll)
        x,y,z = obj[:3]
        if self.nav == 'course' and p.waypoint and galactic_distance(p.position,p.waypoint['position']) > .001:
            w = p.waypoint
            beacon = f'COURSE {w["name"][:14]} ({w["position"][0]:.2f}, {w["position"][1]:.2f})'
        else:
            beacon = f'{label.replace("STATION / ","")[:16]} X{x*c+y*s:+.0f} Y{-x*s+y*c:+.0f} Z{z:+.0f}'
        error = math.degrees(self.slot_error())
        slot = ('DRIVE DISABLED' if self.broken_down else self.autopilot_status() if self.autodock
                else 'AUTOPILOT ARMED' if self.autopilot_armed else f'SLOT {error:+.0f}/14deg '+('CLEAR' if self.dock_clearance else 'R radio'))
        d.text(right-12-len(slot)*11,bottom-26,slot,RED if self.broken_down else GOLD)
        d.text(left+12,bottom-26,beacon[:room-len(slot)-2],GREEN)
        guidance = (('GUIDANCE Y LINING UP  ' if self.guidance_lining_up() else 'GUIDANCE Y  ') if self.course_assist else '')+('FINE ^F' if self.fine_control else '')
        if guidance.strip(): d.text(right-12-len(guidance.strip())*11,bottom-50,guidance.strip(),GOLD)
        d.text(left+12,bottom-50,*self.canopy_speed())
        def centred(text, y, color):
            d.text(cx-len(text)*11//2,y,text,color)
        if shot: centred('INCOMING '+shot['kind'].upper()+' FIRE',bottom-80,shot_color)
        if self.heat >= 70: centred('THERMAL LIMIT 90% / SHIELDS DRAINING - TURN AWAY',bottom-104,RED if self.heat >= 90 else GOLD)
        if self.jump_charge:
            count = max(1,math.ceil(3-self.jump_charge['held']))
            d.fill(cx-300,cy-45,600,90,(4,9,18))
            centred(f'HYPERSPACE IN {count}...',cy-30,GOLD)
            centred('Keep holding H. Release to cancel.',cy+8,GREEN)
        elif self.arrival:
            card = top+(92 if self.alarm else 70)   # below the alarm banner when one is up
            d.fill(cx-305,card,610,82,(4,9,18))
            d.rect(cx-305,card,610,82,GREEN)
            d.text(cx-280,card+15,('ARRIVED AT '+self.arrival['name'].upper())[:50],GOLD)
            d.text(cx-280,card+47,f'Galactic coordinates {p.position[0]:.2f}, {p.position[1]:.2f}',GREEN)

    def canopy_speed(self):
        """The canopy's speed row (text, colour): red while cleared to dock but over the docking limit."""
        text = f'SPEED {self.speed:.0f}'
        if self.dock_clearance and self.speed > DOCK_SPEED_LIMIT: return text+f' / {DOCK_SPEED_LIMIT}',RED
        return text,GREEN

    def draw_canopy(self):
        """The canopy's frame: a dim border and four corner struts, inside the view."""
        d = self.d
        left,top,width,height = cockpit.VIEW
        right,bottom = left+width,top+height
        d.rect(left,top,width,height,(29,42,58))
        for x,dx in ((left,1),(right,-1)):
            d.line(x,top+40,x+70*dx,top,STRUT)
            d.line(x+70*dx,top,x+70*dx,top+30,STRUT)
            d.line(x,bottom-44,x+80*dx,bottom,STRUT)

    def draw_cruise(self):
        """The interstellar cruise's progress, inside the canopy."""
        d,p = self.d,self.p
        left,top,width,height = cockpit.VIEW
        cx = cockpit.VIEW_CENTRE[0]
        trip = self.cruise
        remaining = max(0,trip['duration']-trip['elapsed'])
        d.text(cx-104,top+70,'INTERSTELLAR CRUISE',GREEN)
        d.text(left+40,top+120,('Destination: '+trip['destination']['name'])[:54])
        d.text(left+40,top+160,f'ETA {int(remaining//60)}m {int(remaining%60)}s    FUEL {tank_text(p.fuel)}')
        d.text(left+40,top+200,f'Coordinates {p.position[0]:.3f}, {p.position[1]:.3f}')
        d.rect(left+26,top+250,600,25)
        progress = min(1,trip['elapsed']/trip['duration'])
        for x in range(int(594*progress)): d.line(left+29+x,top+254,left+29+x,top+271)
        d.text(left+40,top+300,'T stops here. 1 map.')

    def draw_cockpit(self):
        """The panels round the canopy: TARGET, SHIP, RADAR, TARGET BEARING, HEAT and the bottom row."""
        self.draw_canopy()
        self.draw_target_panel()
        self.draw_ship_panel()
        self.draw_scanner()
        self.draw_bearing()
        self.draw_heat_instrument()
        self.draw_ship_icon()
        self.draw_gauges()
        self.draw_middle()
        self.draw_modes()
        self.draw_hold()

    def station_services(self):
        """What this system's station offers: the same at every station, plus the Crymto exchange where lawless."""
        services = ['Trade Refuel Repair','Outfit Bank Jobs']
        if PROFILES[self.p.system][0] in LAWLESS: services.append('Crymto exchange')
        return services

    def draw_target_panel(self):
        d,p = self.d,self.p
        x0,y0,w,h = cockpit.TARGET_PANEL
        self.panel_box(cockpit.TARGET_PANEL)
        room = (w-16)//11
        def row(i, text, color=GREEN):
            d.text(x0+8,y0+6+i*22,text[:room],color)
        def heading(kind):
            d.text(x0+8,y0+6,'TARGET',CREAM)
            d.text(x0+w-8-len(kind)*11,y0+6,kind,GOLD)
        target = self.ship_target if self.ship_target is not None else self.enemy
        status = self.target_status()
        pilot = self.targeted_pilot()
        if self.mode != 'flight':
            # Cruise and hyperspace: where the ship is bound.
            heading('COURSE')
            trip = getattr(self,'cruise',None) if self.mode == 'cruise' else getattr(self,'jump_warp',None)
            destination = (trip or {}).get('destination') or p.waypoint
            if destination:
                row(1,destination['name'],CREAM)
                if destination.get('position'): row(2,f'{galactic_distance(p.position,destination["position"]):.2f} LY')
            row(3,'IN TRANSIT',DIM)
        elif pilot is not None:
            heading('PILOT')
            row(1,pilot['name'],CREAM)
            number = pilot.get('number') if comms_number(pilot.get('number')) else ''
            row(2,number or 'no ship number',GREEN if number else DIM)
            row(3,'RANGE '+self.range_text(math.sqrt(sum(v*v for v in self.ship_target[:3]))))
        elif status:
            name,shield,hull = status
            heading('SHIP')
            row(1,name,(255,100,180))
            row(2,f'SHIELD {shield:.0f}%')
            self.panel_bar(x0+8,y0+74,w-16,shield/100,GREEN)
            row(4,f'HULL {hull:.0f}%')
            self.panel_bar(x0+8,y0+118,w-16,hull/100,GREEN if hull >= 25 else RED)
            if target is not None: row(6,'RANGE '+self.range_text(math.sqrt(sum(v*v for v in target[:3]))))
        elif p.deep_space:
            heading('NONE')
            row(1,'Deep space',DIM)
            row(2,'No station here.',DIM)
        else:
            heading('STATION')
            row(1,f'{SYSTEMS[p.system][0]} {stations.TYPE_NAMES[self.station_kind()]}',CREAM)
            for i,line in enumerate(self.station_services()): row(2+i,line)
            d.line(x0+8,y0+120,x0+w-8,y0+120,PANEL_EDGE)
            if not self.docking_permitted(): row(5.5,'DOCKING REFUSED',RED)
            elif self.arrest_pending(): row(5.5,'SURRENDER ONLY',GOLD)
            elif self.dock_clearance > 0: row(5.5,f'CLEARED {self.dock_clearance:.0f} s',GOLD)
            else: row(5.5,'PORTS  R radio',DIM)
            active = self.active_port()
            for i,(port,end) in enumerate((('A','FWD'),('B','AFT'))):
                if port == active: row(6.5+i,f'> {port} ({end})  ACTIVE',GOLD)
                else: row(6.5+i,f'  {port} ({end})')

    def draw_ship_panel(self):
        d,p = self.d,self.p
        x0,y0,w,h = cockpit.SHIP_PANEL
        self.panel_box(cockpit.SHIP_PANEL)
        room = (w-16)//11
        d.text(x0+8,y0+6,'SHIP',CREAM)
        d.text(x0+8,y0+28,self.commander_name()[:room],CREAM)
        d.text(x0+8,y0+50,f'Rank {p.rank}'[:room],DIM)
        bars = (('HULL',f'{p.hull:.0f}%',p.hull/100,GREEN if p.hull >= 25 else RED),
                ('SHIELDS',f'{self.shield:.0f}%',self.shield/100,GREEN if self.shield >= 25 else GOLD),
                ('HEAT',f'{self.heat:.0f}%',self.heat/100,RED if self.heat >= 90 else GOLD if self.heat >= 70 else GREEN),
                ('FUEL',f'{kilolitres(p.fuel)} L {jump_range(p.fuel):.1f} LY',p.fuel/TANK,RED if p.fuel < 1 else GREEN))
        for i,(label,value,fraction,color) in enumerate(bars):
            y = y0+74+i*34
            d.text(x0+8,y,label,GREEN)
            d.text(x0+w-8-len(value)*11,y,value,color)
            self.panel_bar(x0+8,y+22,w-16,fraction,color)

    def draw_ship_icon(self):
        d = self.d
        x0,y0,w,h = cockpit.SHIP_ICON
        self.panel_box(cockpit.SHIP_ICON)
        cx,cy = x0+w//2,y0+53   # above the alarm switch and the Controls button
        # Seen from above with the station at the top: nose up when you face it, nose down when flying away.
        turn = self.station_turn()
        c,s = math.cos(turn),math.sin(turn)
        def at(px,py): return round(cx+px*c-py*s),round(cy+px*s+py*c)
        for a,b in ships.top_view('kestrel',ICON_SHIP,ICON_SHIP):
            d.line(*at(*a),*at(*b),GREEN)
        if self.mode == 'flight' and not self.p.deep_space:
            d.polygon([(cx,y0+4),(cx+5,y0+9),(cx,y0+14),(cx-5,y0+9)],GOLD)   # the station
        # Corner brackets round the outline.
        for x,dx in ((x0+10,1),(x0+w-10,-1)):
            for y,dy in ((y0+6,1),(y0+100,-1)):
                d.line(x,y,x+12*dx,y,PANEL_EDGE)
                d.line(x,y,x,y+12*dy,PANEL_EDGE)

    def station_turn(self):
        """How far round (radians, clockwise on screen) the cockpit ship icon turns so the station is at its top:
        0 facing the station, pi flying straight away. 0 when there is no station in flight."""
        if self.mode != 'flight' or self.p.deep_space or not getattr(self,'station',None): return 0.
        x,y,z = self.station[:3]
        x = x*math.cos(self.roll)+y*math.sin(self.roll)   # as the pilot sees it, rolled with the ship
        return -math.atan2(x,z)

    def gauge_values(self):
        """The gauges: (label, fraction full, colour) for speed, fuel, heat, shields and the weapon's readiness."""
        p = self.p
        weapon = p.rear_laser if self.rear_view else p.laser
        delay = LASERS.get(weapon,LASERS['pulse'])[0]
        ready = 1-min(1,max(0,self.cooldown)/delay)
        armed = not self.rear_view or 'rear' in p.equipment
        return [('SPD',min(1,abs(self.speed)/TOP_SPEED),GREEN),
                ('FUEL',p.fuel/TANK,RED if p.fuel < 1 else GREEN),
                ('HEAT',min(1,self.heat/100),RED if self.heat >= 90 else GOLD if self.heat >= 70 else GREEN),
                ('SHLD',self.shield/100,GREEN if self.shield >= 25 else GOLD),
                ('WPN',ready if armed else 0,RED if 'laser' in self.faults else GREEN if ready >= 1 else GOLD)]

    def draw_gauges(self):
        d = self.d
        x0,y0,w,h = cockpit.GAUGES
        self.panel_box(cockpit.GAUGES)
        for i,(label,fraction,color) in enumerate(self.gauge_values()):
            y = y0+14+i*32
            d.text(x0+10,y,label,GREEN)
            self.panel_bar(x0+62,y+5,w-74,fraction,color,10)

    def draw_middle(self):
        """The middle screen: a header with the page's name between the back and forward arrows, then the page."""
        d = self.d
        x0,y0,w,h = cockpit.MIDDLE
        self.panel_box(cockpit.MIDDLE)
        self.middle_buttons = []
        page = self.middle.page
        back,forward = cockpit.page_arrows()
        for rect,direction in ((back,-1),(forward,1)):
            self.page_arrow(rect,direction)
            self.middle_buttons.append((*rect,lambda direction=direction:self.turn_page(direction)))
        detail = self.page_detail(page)
        left,right = back[0]+back[2]+4,forward[0]-4   # the title sits between the arrows
        if page == 'comms':   # and, on Comms, left of its Full page button (Ctrl+5)
            right -= 113
            self.panel_button(right+4,y0+1,109,'Full page',self.toggle_comms_page,self.middle_buttons)
        title = (cockpit.PAGE_NAMES[page]+(f' ({detail})' if detail else ''))[:(right-left)//11]
        d.text((left+right)//2-len(title)*11//2,y0+2,title,CREAM)
        d.line(x0+6,y0+cockpit.HEADER_H+1,x0+w-6,y0+cockpit.HEADER_H+1,PANEL_EDGE)
        getattr(self,'draw_page_'+page)(x0+10,y0+cockpit.HEADER_H+5,w-20)

    def page_arrow(self, rect, direction):
        """A wireframe arrowhead in the header: pointing left for back, right for forward."""
        x,y,w,h = rect
        cy = y+h//2
        tip,base = (x+7,x+18) if direction < 0 else (x+w-7,x+w-18)
        for dy in range(-6,7,3): self.d.line(base,cy+dy,tip,cy,GOLD)

    def page_detail(self, page):
        """The header's bracketed detail for each page."""
        p = self.p
        if page == 'docking':
            if p.deep_space or self.mode != 'flight': return ''
            return 'PORT '+self.active_port()
        if page == 'target':
            status = self.target_status()
            return status[0] if status else ''
        if page == 'comms':
            if not self.comms_typing_now(): return 'TO '+self.comms_channel_label()
            return 'ENTER sends, TAB channel' if self.comms_line else 'BACKSPACE stops'
        if page == 'nav':
            return p.waypoint['name'] if p.waypoint else ''
        if page == 'cargo': return f'{sum(p.cargo)}/{crates(p.capacity)}'
        if page == 'market':
            system = self.market_ahead()
            return SYSTEMS[system][0] if system is not None else ''
        if page == 'combat': return 'ALARM' if self.alarm else ''
        return ''

    def page_row(self, x, y, width, text, color=GREEN):
        """A page's line of text, cut to the page's width (in pixels)."""
        self.d.text(x,y,text[:width//11],color)

    def draw_page_docking(self, x, top, width):
        d,p = self.d,self.p
        if p.deep_space:
            self.page_row(x,top,width,'No station here.',DIM)
            self.page_row(x,top+24,width,'Deep space: no station in radio range.',DIM)
            return
        name = SYSTEMS[p.system][0].upper()
        if self.mode != 'flight' or sum(v*v for v in self.station) > 1e10:
            # Far off (or cruising): which station, and how far. It shows how far you have come from it, too.
            self.page_row(x,top,width,f'{name} STATION',GOLD)
            self.page_row(x,top+23,width,f'RANGE {self.range_text(math.sqrt(sum(v*v for v in self.station)))}',GREEN)
            return
        r = self.port_readout()
        column = 24*11
        rows = [(f'{name} PORT {r["port"]}',GOLD)]
        if not self.docking_permitted(): rows.append(('CLEARANCE REFUSED',RED))
        elif self.arrest_pending(): rows.append(('SURRENDER ONLY',GOLD))
        elif r['clearance'] > 0: rows.append((f'CLEARANCE {r["clearance"]:.0f} s',GOLD))
        else: rows.append(('CLEARANCE none: R radio',DIM))
        rows.append((f'RANGE {self.range_text(r["range"])}',GREEN))
        cone = math.degrees(stations.APPROACH_CONE)
        rows.append((f'ALIGN {r["align_deg"]:.0f}° / {cone:.0f}',GREEN if r['align_deg'] <= cone else RED))
        tolerance = math.degrees(DOCK_ROLL_TOLERANCE)
        rows.append((f'ROLL {r["roll_deg"]:+.0f}° / {tolerance:.0f}',GREEN if abs(r['roll_deg']) <= tolerance else GOLD))
        speed = r['speed']
        # Red only where the limit matters: near the port, or on the Autopilot's final approach.
        close = r['range'] <= 300 or self.autopilot_stage() == 'docking'
        rows.append((f'SPEED {speed:.0f} / {r["limit"]}',RED if speed > r['limit'] and close else GREEN if speed > 0 else DIM))
        for i,(text,color) in enumerate(rows): self.page_row(x,top+i*23,column,text,color)
        # The approach corridor: the port on the left, 2.5 km out on the right, the cone round the port's axis.
        port_x,right,mid,half = self.corridor_geometry()
        d.text(port_x,top-2,'CORRIDOR 0-2.5 km',DIM)
        for sign in (-1,1): d.line(port_x,mid+sign*4,right,mid+sign*half,PANEL_EDGE)
        for i in range(0,right-port_x,12): d.line(port_x+i,mid,min(right,port_x+i+5),mid,STRUT)
        d.line(port_x,mid-10,port_x,mid+10,GOLD)
        for km,label in ((0,'0'),(1000,'1'),(2000,'2'),(cockpit.CORRIDOR_RANGE,'2.5')):
            tick = port_x+round((right-port_x)*km/cockpit.CORRIDOR_RANGE)
            d.line(tick,mid+half+2,tick,mid+half+6,PANEL_EDGE)
            d.text(tick-len(label)*11//2,mid+half+6,label,DIM)
        mx,my = self.corridor_marker()
        inside = 0 <= r['along'] and r['align_deg'] <= cone
        color = GOLD if inside else RED
        d.line(mx-6,my,mx+5,my-6,color); d.line(mx+5,my-6,mx+5,my+6,color); d.line(mx+5,my+6,mx-6,my,color)

    def corridor_geometry(self):
        """The Docking page's corridor: (port x, 2.5 km x, axis y, the cone's half-height at 2.5 km)."""
        x0,y0,w,h = cockpit.MIDDLE
        return x0+300,x0+w-24,y0+96,40

    def corridor_marker(self):
        """Where the ship's marker sits on the corridor (screen x, y): along the port's axis and across it, on the
        cone's scale; kept inside the corridor's box when out past 2.5 km or off to the side."""
        r = self.port_readout()
        port_x,right,mid,half = self.corridor_geometry()
        span = right-port_x
        x = port_x+span*max(0.,min(1.,r['along']/cockpit.CORRIDOR_RANGE))
        width = cockpit.CORRIDOR_RANGE*math.tan(stations.APPROACH_CONE)   # the cone's half-width at 2.5 km
        y = mid+max(-half-6,min(half+6,r['across']/width*half))
        return x,y

    def draw_page_target(self, x, top, width):
        p = self.p
        other = self.targeted_pilot()
        target = self.ship_target if self.ship_target is not None else self.enemy
        status = self.target_status()
        if other is not None:
            number = other.get('number') if comms_number(other.get('number')) else None
            name = other['name']   # the live presence name: a session's lookup can be older than a rename
            rng = 'RANGE '+self.range_text(math.sqrt(sum(v*v for v in self.ship_target[:3])))
            self.page_row(x,top,width-len(rng)*11-11,'PILOT '+name,CREAM)
            self.d.text(x+width-len(rng)*11,top,rng,GREEN)
            self.page_row(x,top+22,width,'NUMBER '+(number or 'none'),GREEN if number else DIM)
            if number is None: return
            x0,y0,w,h = cockpit.MIDDLE
            for i,(text,color) in enumerate(self.history_lines(number,(y0+h-6-(top+44))//22,name,width//11)):
                self.page_row(x,top+44+i*22,width,text,color)
            if getattr(self,'remote_save',None) is not None:
                label = 'Report name Ctrl+T'
                self.panel_button(x+width-len(label)*11-12,top+44,len(label)*11+12,label,self.report_target_name,self.middle_buttons)
            return
        if status:
            name,shield,hull = status
            self.page_row(x,top,width,name,(255,100,180))
            if target is not None:
                self.page_row(x,top+23,width,'RANGE '+self.range_text(math.sqrt(sum(v*v for v in target[:3]))))
            bar = width-150
            for i,(label,value) in enumerate((('SHIELD',shield),('HULL',hull))):
                y = top+52+i*30
                self.page_row(x,y,140,f'{label} {value:.0f}%')
                self.panel_bar(x+140,y+6,bar,value/100,GREEN if value >= 25 else RED,10)
            if self.enemy is not None and target is self.enemy: self.page_row(x,top+116,width,'HOSTILE: it has you targeted.',RED)
            return
        if self.ship_target is not None:
            self.page_row(x,top,width,'SHIP',CREAM)
            self.page_row(x,top+23,width,'RANGE '+self.range_text(math.sqrt(sum(v*v for v in self.ship_target[:3]))))
            return
        self.page_row(x,top,width,'Nothing targeted.',DIM)
        self.page_row(x,top+23,width,'TAB picks a ship; or click one on the radar.',DIM)

    def draw_page_comms(self, x, top, width):
        """The 0.11 comms log (newest at the bottom), the typing line with its priority, and the buttons: Herbert's
        while he can be called, then the quick replies that fit."""
        d = self.d
        view = getattr(self,'frame_view',None) or self.comms.view()
        x0,y0,w,h = cockpit.MIDDLE
        chars = width//11
        type_y,buttons_y = y0+h-50,y0+h-28
        rows = []
        for message in view['messages'][-COMMS_PANEL_LINES:]:
            color = self.comms_color(message)
            rows += [(row,color) for row in self.comms_rows(message,chars)]
        if view['errors']: rows.append((str(view['errors'][-1])[:chars],RED))
        step = 19
        rows = rows[-((type_y-top)//step):]
        if not rows: self.page_row(x,top,width,'No messages yet.',DIM)
        for i,(row,color) in enumerate(rows): d.text(x,top+i*step,row,color)
        # The typing line: what is typed (or how to start), then the priority (P or a click).
        word = self.comms_priority_label()
        word_x = x+width-len('SÉCURITÉ')*11
        word_color = RED if self.comms_priority in ('distress','urgency') else GOLD if self.comms_priority == 'safety' else DIM
        line_w = word_x-x-12
        if self.comms_typing_now():
            self.text_cursor(x,type_y,'> '+self.comms_line[-(line_w//11-3):])
        elif self.comms_shown():
            self.page_row(x,type_y,line_w,'ENTER types, P priority',GREEN)
        else:
            self.page_row(x,type_y,line_w,'Typing waits for the jump.',DIM)
        d.text(word_x,type_y,word,word_color)
        if self.comms_shown():
            self.middle_buttons.append((x,type_y,line_w,22,self.start_comms_typing))
            self.middle_buttons.append((word_x-4,type_y,len(word)*11+8,22,self.cycle_comms_priority))
        # The buttons: Herbert's, then the quick replies that fit.
        bx,end = x,x+width
        for w_,label,action in (self.herbert_actions() if self.mode in COMMS_PAGE_MODES else []):
            self.panel_button(bx,buttons_y,w_,label,action,self.middle_buttons)
            bx += w_+6
        if not self.comms_shown(): return
        for label,text in COMMS_QUICK:
            w_ = len(label)*11+12
            if bx+w_ > end: break
            self.panel_button(bx,buttons_y,w_,label,lambda text=text:self.quick_reply(text),self.middle_buttons)
            bx += w_+6

    def draw_page_nav(self, x, top, width):
        p = self.p
        w = p.waypoint
        if w:
            self.page_row(x,top,width,f'COURSE {w["name"]}  {galactic_distance(p.position,w["position"]):.2f} LY',GOLD)
            fuel = self.jump_fuel_to(w)
            self.page_row(x,top+23,width,f'JUMP FUEL {litres(fuel)[:-2]} / {litres(p.fuel)} aboard'+('  NOT ENOUGH' if fuel > p.fuel else ''),
                          RED if fuel > p.fuel else GREEN)
        else:
            self.page_row(x,top,width,'No course. 1 Nav picks a destination.',DIM)
            self.page_row(x,top+23,width,f'FUEL {tank_text(p.fuel)}',GREEN)
        if self.jump_charge:
            count = max(1,math.ceil(3-self.jump_charge['held']))
            self.page_row(x,top+52,width,f'HYPERSPACE IN {count}... to {self.jump_charge["destination"]["name"]}',GOLD)
            self.page_row(x,top+75,width,'Keep holding H. Release to cancel.',GREEN)
        elif self.mode == 'hyperspace':
            trip = getattr(self,'jump_warp',None) or {}
            self.page_row(x,top+52,width,'IN HYPERSPACE to '+(trip.get('destination') or {}).get('name','?'),GOLD)
        elif self.mode == 'cruise' and getattr(self,'cruise',None):
            trip = self.cruise
            remaining = max(0,trip['duration']-trip['elapsed'])
            self.page_row(x,top+52,width,f'CRUISE ETA {int(remaining//60)}m {int(remaining%60)}s  T cancels',GOLD)
        elif w:
            self.page_row(x,top+52,width,'Hold H 3 s to jump; T cruise.',DIM)
        if self.mode == 'flight':
            obj,label = self.active_navigation()
            if obj is not None and not (self.nav == 'course' and p.waypoint):
                self.page_row(x,top+104,width,f'NAV {label}  {self.range_text(math.sqrt(sum(v*v for v in obj[:3])))}',GREEN)

    def draw_page_cargo(self, x, top, width):
        rows,_ = self.cargo_sales()
        if not rows:
            self.page_row(x,top,width,'The hold is empty.',DIM)
            self.page_row(x,top+23,width,'7 Cargo shows the best sales once you buy.',DIM)
            return
        flare = solar_flare()
        self.page_row(x,top,width,f'{"GOOD":<11}{"QTY":>3} {"PAID":>5} {"HERE":>5}  BEST SALE',DIM)
        shown = rows if len(rows) <= 5 else rows[:4]
        for i,(good,tonnes,paid,local,best) in enumerate(shown):
            here = '-' if local is None else str(local)
            sale = 'no signal' if flare else 'none in range' if best is None else f'{best[0]:>4} {SYSTEMS[best[1]][0]}'
            gain = None if flare or best is None else best[0]-paid
            color = GREEN if gain is None else (120,220,140) if gain > 0 else (200,120,110)
            name = self.page_good_name(good)
            self.page_row(x,top+23+i*23,width,f'{name:<11}{tonnes:>3} {paid:>5} {here:>5}  {sale}',color)
        if len(rows) > 5: self.page_row(x,top+23+4*23,width,f'+{len(rows)-4} more: 7 Cargo',DIM)

    @staticmethod
    def page_good_name(good):
        """A good's name for the middle screen's columns (at most 11 characters); contraband ends in *."""
        name = GOODS[good] if len(GOODS[good]) <= 10 else GOODS[good].split()[-1]
        return name+(' *' if good in ILLEGAL else '')

    def market_ahead(self):
        """The system whose station is ahead: this one's in flight, the course's world in cruise or deep space."""
        p = self.p
        if self.mode == 'flight' and not p.deep_space: return p.system
        w = p.waypoint
        system = w.get('system') if isinstance(w,dict) else None
        return system if type(system) is int and 0 <= system < len(SYSTEMS) else None

    def draw_page_market(self, x, top, width):
        system = self.market_ahead()
        if system is None:
            self.page_row(x,top,width,'No station ahead.',DIM)
            self.page_row(x,top+23,width,'Lock a course to a world to see its prices.',DIM)
            return
        flare = solar_flare() and (system != self.p.system or self.p.deep_space)   # a flare blanks remote prices only
        column = width//2
        for c in range(2): self.page_row(x+c*column,top,column,f'{"GOOD":<12} {"BUY":>4} {"SELL":>4}',DIM)
        for good,name in enumerate(GOODS):
            cx,cy = x+(good//5)*column,top+20+(good%5)*20
            label = self.page_good_name(good)
            if flare: prices = static(9)
            else: prices = f'{quote(system,good,True):>4} {quote(system,good,False):>4}'
            self.page_row(cx,cy,column,f'{label:<12} {prices}',(120,140,150) if flare else GREEN)
        if flare: self.page_row(x,top+122,width,f'SOLAR FLARE: no price signal for about {math.ceil(flare/60)} min.',(220,110,80))
        else: self.page_row(x,top+122,width,'cr a crate, latest known. * contraband',DIM)

    def draw_page_combat(self, x, top, width):
        p = self.p
        heat_color = RED if self.heat >= 90 else GOLD if self.heat >= 70 else GREEN
        self.page_row(x,top,width,f'HEAT {self.heat:.0f}% / LIMIT 90',heat_color)
        self.panel_bar(x+230,top+6,width-230,self.heat/100,heat_color,10)
        weapon = p.rear_laser if self.rear_view else p.laser
        ready = dict((label,fraction) for label,fraction,_ in self.gauge_values())['WPN']
        state = 'FAULT' if 'laser' in self.faults else 'READY' if ready >= 1 else 'COOLING'
        self.page_row(x,top+23,width,f'{"REAR " if self.rear_view else ""}{LASER_STRIP[weapon]} {state}',RED if state == 'FAULT' else GREEN)
        self.page_row(x,top+46,width,f'AGM {p.missiles}   MINES {p.mines}',GREEN)
        status = self.target_status()
        if self.enemy is not None:
            full = ENEMY_STRENGTH.get(self.enemy_kind,6)
            half = full/2
            strength = max(0,min(full,self.enemy[3]))
            shield,hull = max(0,strength-half)/half*100,min(strength,half)/half*100
            distance = self.range_text(math.sqrt(sum(v*v for v in self.enemy[:3])))
            self.page_row(x,top+75,width,f'ENEMY {self.enemy_kind.upper()} {distance}  SHIELD {shield:.0f}%  HULL {hull:.0f}%',(255,100,180))
            self.page_row(x,top+98,width,'TARGETING YOU: '+self.enemy_kind.upper(),RED)
        else:
            if status: self.page_row(x,top+75,width,f'TARGET {status[0]}  HULL {status[2]:.0f}%',(255,100,180))
            self.page_row(x,top+98,width,'Nobody has you targeted.',DIM)
        if self.alarm: self.page_row(x,top+121,width,'ALARM: '+self.alarm+'  X silences',RED)

    def draw_modes(self):
        """The mode list: the seven pages; the one shown gold with an arrowhead, a lit one red with a dot."""
        d = self.d
        self.mode_buttons = []
        self.panel_box(cockpit.MODES)
        for page,(x,y,w,h) in cockpit.mode_rows():
            selected,lit = page == self.middle.page,page in self.middle.lit
            color = GOLD if selected else RED if lit else DIM
            cy = y+h//2
            if selected:
                for dy in range(-5,6,2): d.line(x+6,cy+dy,x+14,cy,GOLD)
            elif lit:   # a round dot
                d.fill(x+7,cy-4,6,9,RED); d.fill(x+6,cy-3,8,7,RED); d.fill(x+5,cy-2,10,5,RED)
            d.text(x+22,y+1,cockpit.PAGE_NAMES[page],color)
            self.mode_buttons.append((x,y,w,h,lambda page=page:self.select_page(page)))

    def draw_hold(self):
        d,p = self.d,self.p
        x0,y0,w,h = cockpit.HOLD
        self.panel_box(cockpit.HOLD)
        used = sum(p.cargo)
        d.text(x0+8,y0+6,'CRATES',CREAM)
        d.text(x0+8,y0+28,f'{used}/{p.capacity}'[:(w-16)//11],GREEN)
        self.panel_bar(x0+8,y0+54,w-16,used/max(1,p.capacity),GOLD if used >= p.capacity else GREEN)
        aboard = sorted((n,good) for good,n in enumerate(p.cargo) if n > 0)[::-1]
        lines = [f'{SHORT_GOODS[good]:<5}{n:>3}' for n,good in aboard]
        if len(lines) > 5: lines = lines[:4]+[f'+{len(lines)-4} more']
        for i,line in enumerate(lines): d.text(x0+8,y0+68+i*21,line,DIM)

    def object(self,obj,kind):
        """A round body (sun, planet, asteroid, mine, ore) as a filled outline, or the station. Ships: draw_ship."""
        if kind == 'station': return self.draw_station()
        projected = self.project(obj)
        if projected is None: return
        sx,sy,scale = projected
        if sx < -800 or sx > W+800 or sy < -800 or sy > H+800: return
        angle = self.roll if self.rear_view else -self.roll
        count = 24 if kind in ('sun','planet') else 7 if kind == 'asteroid' else 6 if kind == 'mine' else 4
        radius = 220 if kind == 'sun' else self.planet_radius if kind == 'planet' else 42 if kind == 'asteroid' else 9 if kind == 'mine' else 7
        points = [(math.cos(i*2*math.pi/count)*radius*(1 if kind != 'asteroid' else 0.85+0.15*(i%3)), math.sin(i*2*math.pi/count)*radius) for i in range(count)]
        edges = [(i,(i+1)%count) for i in range(count)]
        color = RED if kind == 'mine' else (90,150,220) if kind == 'planet' else GOLD if kind in ('sun','asteroid') else (150,190,255)
        c,s = math.cos(angle),math.sin(angle)
        points = [(sx+(x*c-y*s)*scale,sy+(x*s+y*c)*scale) for x,y in points]
        self.d.polygon(points,SPACE,centre=(sx,sy))
        for a,b in edges: self.d.line(*points[a],*points[b],color)
        if abs(obj[2]) > 150:
            self.view_labels.append((kind.upper(),sx-65,sy+110*scale,color))

    SHIP_COLOURS = {'trader': (205,205,215), 'pirate': RED, 'disabled': GOLD}   # police and other pilots: blue
    FAR_MARK = 14   # px: a ship shorter than this on screen is one line nose to tail
    LOD_SIZE = 76   # px: a ship less than this across on screen (its larger side) leaves out its smallest faces:
    LOD_SHARE = .002   # those under this share of its size squared (11.6 px² at 76 px across, 0.6 px² at 17)

    def draw_ship(self, obj, kind, name, facing, up):
        """A ship of model `name` at camera-relative centre obj[:3], nose along `facing`, top along `up`: an opaque
        wireframe solid in its kind's colour, depth-shaded; one line nose to tail when it is under FAR_MARK px long."""
        colour = self.SHIP_COLOURS.get(kind,(120,170,255))
        centre = list(obj[:3])
        near = 6.
        half,ez = ships.model(name).length/2,ships.basis(facing,up)[2]
        nose,tail = ([c+k*e for c,e in zip(centre,ez)] for k in (half,-half))
        # screen_length is 0.0 with an end behind the camera (then the model is drawn, cut) and also head-on, where
        # the ship still shows its cross-section: so it is far only when its broadside size there is small too.
        middle = self.project(centre)
        length = ships.screen_length(name,centre,facing,up,self.project)
        far = (self.project(nose) is not None and self.project(tail) is not None and middle is not None
               and max(length,2*half*middle[2]) < self.FAR_MARK)
        if far:
            self.view_segment(nose,tail,colour,0.,0.,near)
        else:
            # Camera space (x right, y down the screen, z ahead) is right-handed like the model's frame: a rotation.
            # Level of detail: a ship under LOD_SIZE px across leaves out its smallest faces. Its size there is at
            # least its nose-to-tail length over root 2, so only a ship shorter than that is measured.
            small = (self.project,self.LOD_SIZE,self.LOD_SHARE) if length < self.LOD_SIZE*1.5 else None
            items = ships.paint(name,centre,facing,up,rear=self.rear_view,near=near,once=True,lod=small,items=False)
            sign,pts = (-1. if self.rear_view else 1.),items.points
            used = {i for op in items.order for i in (op[1] if op[0] == 'face' else op[1:3])}
            front = [sign*pts[i][2] for i in used if sign*pts[i][2] > near]
            lo,hi = (min(front),max(front)) if front else (0.,0.)
            self.draw_solid(items,colour,lo,hi,near)
        projected = self.project(obj)
        if projected and abs(obj[2]) > 150 and -800 <= projected[0] <= W+800 and -800 <= projected[1] <= H+800:
            sx,sy,scale = projected
            self.view_labels.append((kind.upper(),sx-65,sy+110*scale,colour))

    def draw_solid(self, items, colour, lo, hi, near=6.):
        """Painted items in order: ('face', points) filled with SPACE, ('line', a, b) in `colour` (or the item's own
        fourth element), depth-shaded from full at `lo` to 35 % at `hi`; cut at the near plane, clipped to the view."""
        # view_fill and view_segment inlined, each point's depth and projection worked out once (points shared by
        # several items are the same objects; a ships.Painted list carries them by index): the same calls with the
        # same numbers, made faster.
        rear = self.rear_view
        roll = -self.roll if rear else self.roll
        c,s = math.cos(roll),math.sin(roll)
        cx,cy = cockpit.VIEW_CENTRE
        left,top,width,height = cockpit.VIEW
        right,bottom = left+width,top+height
        span,floor = hi-lo,1.0-stations.DIM_FLOOR
        edge,front = max(near+.01,5.),max(near,5.)   # past these every point is in front and projects
        line,polygon,cache = self.d.line,self.d.polygon,{}
        def view(q):   # (depth, sx, sy), sx None behind the camera
            x,y,z = q[0],q[1],q[2]
            if rear: x,z = -x,-z
            if z <= 5: return (z,None,None)
            scale = cockpit.VIEW_SCALE/z
            return (z,cx+(x*c+y*s)*scale,cy+(-x*s+y*c)*scale)
        def seen(q):   # view(q), cached by the point's identity
            got = cache.get(id(q))
            if got is None: got = cache[id(q)] = view(q)
            return got
        order = getattr(items,'order',None)
        if order is not None and (len(order) == len(items) or not items):   # a ships.Painted, full or lean
            points,scale = items.points,cockpit.VIEW_SCALE
            depth = [-z for _,_,z in points] if rear else [z for _,_,z in points]
            if depth and min(depth) > edge:   # the whole ship in front: no cuts, every point on screen; view() inlined
                if rear: at = [(cx+(-x*c+y*s)*(scale/-z),cy+(x*s+y*c)*(scale/-z)) for x,y,z in points]
                else: at = [(cx+(x*c+y*s)*(scale/z),cy+(-x*s+y*c)*(scale/z)) for x,y,z in points]
                inside = [left <= sx <= right and top <= sy <= bottom for sx,sy in at]
                for op in order:
                    if op[0] == 'face':
                        if len(op[1]) >= 3: polygon([at[i] for i in op[1]],SPACE)
                        continue
                    i,j = op[1],op[2]
                    (xa,ya),(xb,yb) = at[i],at[j]
                    if inside[i] and inside[j]: got = xa,ya,xa+(xb-xa),ya+(yb-ya)
                    else:
                        got = clip_line(xa,ya,xb,yb,left,top,right,bottom)
                        if not got: continue
                    if span <= 0: line(*got,tuple(colour)); continue
                    t = ((depth[i]+depth[j])/2-lo)/span   # stations.depth_colour, inlined
                    k = 1.0-floor*(0.0 if not t > 0.0 else t if t < 1.0 else 1.0)
                    line(*got,(int(colour[0]*k+.5),int(colour[1]*k+.5),int(colour[2]*k+.5)))
                return
            shown = [view(q) for q in points]
            if not items:   # lean: the items from the order
                items = [('face',[points[i] for i in op[1]]) if op[0] == 'face' else ('line',points[op[1]],points[op[2]])
                         for op in order]
            steps = ((item,[shown[i] for i in op[1]] if op[0] == 'face' else (shown[op[1]],shown[op[2]]))
                     for op,item in zip(order,items))
        else:
            steps = ((item,[seen(q) for q in item[1]] if item[0] == 'face' else (seen(item[1]),seen(item[2])))
                     for item in items if item[0] in ('face','line'))
        for item,ends in steps:
            if item[0] == 'face':
                if all(z > edge for z,_,_ in ends):
                    if len(ends) >= 3: polygon([(sx,sy) for _,sx,sy in ends],SPACE)
                else: self.view_fill(item[1],SPACE,near)
                continue
            (za,xa,ya),(zb,xb,yb) = ends
            base = item[3] if len(item) > 3 else colour
            if za <= front or zb <= front:
                self.view_segment(item[1],item[2],base,lo,hi,near); continue
            if left <= xa <= right and top <= ya <= bottom and left <= xb <= right and top <= yb <= bottom:
                got = xa,ya,xa+(xb-xa),ya+(yb-ya)   # clip_line's answer for a segment inside the view
            else:
                got = clip_line(xa,ya,xb,yb,left,top,right,bottom)
                if not got: continue
            if span <= 0: line(*got,tuple(base)); continue
            t = min(1.0,max(0.0,((za+zb)/2-lo)/span))   # stations.depth_colour, inlined
            k = 1.0-floor*t
            line(*got,(int(base[0]*k+.5),int(base[1]*k+.5),int(base[2]*k+.5)))

    def view_segment(self, a, b, color, lo, hi, near=6.):
        """A camera-relative line, cut where it crosses the near plane and clipped to the view, shaded by its depth."""
        depth = (lambda q: -q[2]) if self.rear_view else (lambda q: q[2])
        left,top,width,height = cockpit.VIEW
        za,zb = depth(a),depth(b)
        if za <= near and zb <= near: return
        if za <= near or zb <= near:
            t = (near-za)/(zb-za)
            cut = [p+t*(q-p) for p,q in zip(a,b)]
            a,b = (cut,b) if za <= near else (a,cut)
        pa,pb = self.project(a),self.project(b)
        if pa is None or pb is None: return
        line = clip_line(pa[0],pa[1],pb[0],pb[1],left,top,left+width,top+height)
        if line: self.d.line(*line,stations.depth_colour(color,(max(za,near)+max(zb,near))/2,lo,hi))

    def view_fill(self, points, colour, near=6.):
        """A camera-relative polygon filled in `colour`, cut at the near plane."""
        depth = (lambda q: -q[2]) if self.rear_view else (lambda q: q[2])
        shown = [self.project(q) for q in clip_polygon_near(points,depth,near+.01)]
        shown = [(sx,sy) for sx,sy,_ in (q for q in shown if q)]
        if len(shown) >= 3: self.d.polygon(shown,colour)

    def draw_station(self):
        """The station as a solid from its model: faces turned towards the camera filled with space, far first, each
        followed by its slot (black) and the lines on it, hull green, ports and their slot light bars gold, so the
        near side hides the far. Everything reaching behind the camera is cut at the near plane, lines to the view."""
        centre,axis = self.station,self.station_axis
        if sum(v*v for v in centre) > 1e10: return   # beyond 100 km: too small to see
        kind = self.station_kind()
        verts,_ = stations.model(kind)
        # The model sits in the un-rolled flight frame; `project` adds the ship's roll and the rear view's flip,
        # so on screen the station turns by station_angle - roll, as the flat station did.
        ex,ey,ez = (stations.to_view(e,(0.,0.,0.),axis,self.station_angle) for e in ((1.,0.,0.),(0.,1.,0.),(0.,0.,1.)))
        near = 6.
        depth = (lambda q: -q[2]) if self.rear_view else (lambda q: q[2])
        left,top,width,height = cockpit.VIEW
        right,bottom = left+width,top+height
        # Depth shading: the nearest vertex in front of the camera is full brightness, the farthest 35 %.
        front = [z for z in (depth([centre[i]+x*ex[i]+y*ey[i]+z*ez[i] for i in range(3)]) for x,y,z in verts) if z > near]
        lo,hi = (min(front),max(front)) if front else (0.,0.)
        box = self.approach_box()   # in its port's plane: drawn on its slot, under the port's own gold lines
        box_z = 0. if self.active_port() == 'A' else stations.LENGTH
        run = []   # faces and lines between slots, drawn together through draw_solid
        for item in stations.paint(kind,centre,axis,self.station_angle,rear=self.rear_view,near=near):
            if item[0] == 'slot':
                self.draw_solid(run,None,lo,hi,near); run = []
                self.view_fill(item[1],STATION_SLOT,near)
                if box and item[2] == box_z:
                    for a,b in zip(box,box[1:]+box[:1]): self.view_segment(a,b,APPROACH_BOX,0.,0.,near)
            elif item[0] == 'face': run.append(item)
            else: run.append(('line',item[1],item[2],GOLD if item[3] else GREEN))
        self.draw_solid(run,None,lo,hi,near)
        middle = [c+a*stations.LENGTH/2 for c,a in zip(centre,axis)]
        distance = math.sqrt(sum(v*v for v in middle))
        shown = self.project(middle)
        if shown is None: return
        sx,sy,scale = shown
        if distance <= STATION_NUMBER_RANGE and left < sx-12 and sx+12 < right and top < sy-10 and sy+10 < bottom:
            self.d.text(sx-11,sy-9,f'{self.p.system+1:02d}',GOLD)
        if distance > 150 and left-200 < sx < right+200 and top-200 < sy < bottom+200:
            self.view_label('STATION',sx-65,sy+110*scale,GREEN)
        # The active port's label, unless the gold nav marker already names it.
        name = self.active_port()
        port = stations.ports(centre,axis)[name]['position']
        shown = self.project(port)
        if shown and not self.active_navigation()[1].endswith(' / PORT '+name) and sum(v*v for v in port) <= STATION_NUMBER_RANGE**2:
            sx,sy,_ = shown
            if left+6 < sx-33 and sx+33 < right-6 and top+28 < sy+12 and sy+33 < bottom-50:
                self.d.text(sx-33,sy+12,'PORT '+name,GOLD)


def damage_line(labels, room):
    """'DAMAGE: ' and the fault labels two spaces apart in `room` characters, dropping whole labels from the end
    (with '+N' saying how many) rather than cutting one mid-word."""
    for shown in range(len(labels), -1, -1):
        rest = len(labels)-shown
        text = 'DAMAGE: '+'  '.join(labels[:shown])+(('  ' if shown else '')+f'+{rest}' if rest else '')
        if len(text) <= room: return text
    return 'DAMAGE'[:room]


def credits_line(credits, crymto, kills, room):
    """The top-right credits line in `room` characters: CR, CYM and KILLS two spaces apart, then one; then
    Crymto goes, then kills. An item goes whole: a number is never cut."""
    cr,cym,k = f'CR {credits:.0f}',f'CYM {crymto}',f'KILLS {kills}'
    for items in ((cr,cym,k),(cr,k)):
        for gap in ('  ',' '):
            if len(text := gap.join(items)) <= room: return text
    return cr


clip_polygon_near = stations.clip_polygon_near


def clip_line(x1, y1, x2, y2, left, top, right, bottom):
    """The part of a screen segment inside the rectangle (Liang-Barsky), or None."""
    dx,dy = x2-x1,y2-y1
    t0,t1 = 0.,1.
    for p,q in ((-dx,x1-left),(dx,right-x1),(-dy,y1-top),(dy,bottom-y1)):
        if p == 0:
            if q < 0: return None
            continue
        t = q/p
        if p < 0:
            if t > t1: return None
            t0 = max(t0,t)
        else:
            if t < t0: return None
            t1 = min(t1,t)
    return x1+t0*dx,y1+t0*dy,x1+t1*dx,y1+t1*dy


def self_test():
    p = Pilot()
    initial = p.credits
    p.trade(0,True); p.trade(0,False)
    assert p.credits < initial and p.cargo[0] == 0
    p.cargo = [20]+[0]*(len(GOODS)-1); before = p.credits
    p.trade(0,True)
    assert p.credits == before and sum(p.cargo) == 20
    assert quote(0,0) < quote(1,0,False) and quote(1,5) < quote(0,5,False)
    assert distance(0,0) == 0 and 0 < distance(0,1) < 7
    print('Economy spread, cargo capacity and navigation checks passed.')


def grant_testing_credits(amount):
    """Explicit offline testing tool; caller must hold the game's save lock."""
    if type(amount) is not int or not 1 <= amount <= 1000000000:
        raise ValueError('Testing grant must be 1 to 1,000,000,000 credits.')
    raw = SAVE.read_bytes()
    data = json.loads(raw)
    pilot = Pilot()
    for key in vars(pilot):
        if key in data: setattr(pilot,key,data[key])
    pilot.validate()
    backup = SAVE.with_name('save.before-test-grant-'+uuid.uuid4().hex[:12]+'.json')
    backup.write_bytes(raw)
    data['credits'] = pilot.credits+amount
    temp = SAVE.with_suffix('.grant.tmp')
    temp.write_text(json.dumps(data,allow_nan=False,indent=2)+'\n',encoding='utf-8')
    temp.replace(SAVE)
    print(f'Added {amount:,} testing credits. Wallet: {data["credits"]:,.2f}. Backup: {backup}')


def notify(text):
    platforms.notify(GAME_NAME,text)


def update_available():
    """A newer published release for an installed copy, or None. Checked before the window opens; failures stay silent."""
    here = Path(__file__).resolve().parent
    # Only installed copies update themselves; source checkouts are left to Git.
    if not (here/'install-info.json').is_file() or not (here/'update.py').is_file(): return None
    if os.environ.get('RIFTDOGS_NO_UPDATE_CHECK') == '1' or '--no-update-check' in sys.argv: return None
    latest = UpdateNotice.fetch_latest()
    return latest if UpdateNotice.newer(latest) else None


def install_update(latest):
    """Run update.py once the player has agreed. The log goes beside the save; True when installed."""
    here = Path(__file__).resolve().parent
    try:
        result = subprocess.run([sys.executable,str(here/'update.py')],stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=300)
        ok,log = result.returncode == 0,result.stdout+result.stderr
    except (OSError,subprocess.TimeoutExpired) as error: ok,log = False,str(error)
    try:
        SAVE.parent.mkdir(parents=True,exist_ok=True)
        (SAVE.parent/'update.log').write_text(f'{time.ctime()} update to {latest}\n{log}',encoding='utf-8')
    except OSError: pass
    return ok


def restart_updated():
    here = Path(__file__).resolve().parent
    platforms.restart([sys.executable,str(here/'riftdogs.py'),*sys.argv[1:],'--no-update-check'])


def pilot_number(client):
    """The pilot number the server issued at check-in, or None: nobody plays without one."""
    import checkin
    state = client.snapshot() if client else checkin.load_state()
    number = state.get('number') if isinstance(state,dict) else None
    return number if type(number) is str and number else None


def start_offline_game(config, save):
    """The offline game is `save`, kept on this computer and never sent to a server. The first time there is none, it
    starts as a copy of the last online pilot's local save (and engineering records) when this computer has one;
    otherwise a fresh pilot. An offline game that exists is never replaced."""
    import shutil
    from save_sync import read_token,slot_name
    save = Path(save)
    if save.exists(): return
    try: copy = save.parent/'servers'/slot_name(read_token(config['token_file']))
    except (OSError,ValueError,KeyError,TypeError): return
    save.parent.mkdir(parents=True,exist_ok=True)
    for path in [copy/'save.json',*copy.glob('engineering-*.json')]:
        if (save.parent/path.name).exists(): continue   # an offline engineering record is the offline game's own
        try: shutil.copyfile(path,save.parent/(save.name if path.name == 'save.json' else path.name))
        except OSError: pass


def main():
    global SAVE
    platforms.prepare()
    if '--version' in sys.argv:
        print(VERSION)
        return
    if '--self-test' in sys.argv:
        self_test()
        return
    parser = argparse.ArgumentParser(description='Riftdogs — online play is the shared galaxy; offline play is a separate game on this computer')
    parser.add_argument('--offline',action='store_true',help='Play offline: the notice, then the offline game (never counts online)')
    parser.add_argument('--server')
    parser.add_argument('--token-file',type=Path)
    parser.add_argument('--allow-lan',action='store_true')
    parser.add_argument('--import-local-save',action='store_true',help='Accepted for old launchers: the offline game is never imported online')
    parser.add_argument('--restore-server-save',action='store_true')
    parser.add_argument('--offline-if-unavailable',action='store_true',help='Accepted for old launchers: a server that is down opens the offline notice')
    options, _ = parser.parse_known_args()
    display = None
    scratch = None
    instance_file = None
    remote = None
    game = None
    presence = None
    client = None
    try:
        offline_save = SAVE
        if options.offline and options.server: raise ValueError('Choose --offline or --server')
        if options.server and not options.token_file: raise ValueError('--server requires --token-file')
        if not options.server and (options.token_file or options.import_local_save or options.restore_server_save):
            raise ValueError('Server options require --server')
        testing = '--smoke-test' in sys.argv or '--grant-test-credits' in sys.argv
        # Nothing installs without the player's yes, and the game does not start until they answer.
        latest = None if testing else update_available()
        if not testing:
            import checkin
            FEEDBACK_OUTBOX.mkdir(parents=True,exist_ok=True)
            client = checkin.CheckinClient(FEEDBACK_OUTBOX)
            client.start()   # waits quietly for an email on a first launch; the start screen wakes it
        if testing and options.server: raise ValueError('Testing CLI tools require offline mode')
        if '--smoke-test' in sys.argv:
            scratch = tempfile.TemporaryDirectory(prefix='riftdogs-smoke-')
            SAVE = Path(scratch.name)/'save.json'
        unsaved = False   # offline play: SAVE is the offline game, which never goes to a server
        if not testing:
            from startup import StartScreen,load_connection
            config = load_connection()
            if options.server:
                config.update(server=options.server,token_file=str(options.token_file),
                              allow_lan=options.allow_lan,import_local_save=options.import_local_save)
            display = Display()
            screen = StartScreen(display,config,update=latest,checkin=client)
            if options.server: screen.selected = 0
            if options.offline: screen.open_notice()   # --offline: the same notice, then the offline game
            try:
                while True:
                    choice = screen.choose()
                    if choice == 'quit': return
                    if choice == 'update':
                        if screen.install(install_update):
                            screen.close(); display.quit(); display = None
                            restart_updated()
                        continue
                    config = screen.config
                    if choice == 'unsaved':
                        if not pilot_number(client):   # the start screen checks too; this is the last word
                            screen.ask_for_number()
                            continue
                        unsaved = True
                        break
                    from startup import DEFAULT_SERVER
                    if config['server'].strip().rstrip('/') == DEFAULT_SERVER and not pilot_number(client):
                        screen.ask_for_number()   # no online play either without the pilot number
                        continue
                    SAVE = offline_save
                    remote = None
                    from save_sync import RemoteSave,UpdateRequired,pick_server
                    try:
                        screen.error = 'Connecting to your progress server...'
                        screen.draw()
                        # Fallback addresses (for example the host's home-network name) cover a public link that is down.
                        server = pick_server([config['server']]+config.get('fallback_servers',[]),config['allow_lan'])
                        remote = RemoteSave(server,config['token_file'],offline_save.parent,config['allow_lan'])
                        SAVE = remote.save_path
                        screen.error = 'Connecting to your progress server...'
                        screen.draw()
                        SAVE.parent.mkdir(parents=True,exist_ok=True)
                        instance_file = SAVE.with_suffix('.lock').open('a')
                        try: platforms.lock(instance_file)
                        except OSError: raise RuntimeError('Riftdogs is already running for this save. Close it before starting another copy.') from None
                        # --offline-if-unavailable no longer keeps saved play going without the server: the notice instead.
                        # The offline game never counts online, so it is never imported into an account.
                        remote.prepare(None,options.restore_server_save,False)
                        break
                    except (OSError,RuntimeError,ValueError) as error:
                        if instance_file: instance_file.close(); instance_file = None
                        remote = None
                        # Can't reach the server (or it needs a newer game): the notice offers unsaved play.
                        if isinstance(error,(OSError,UpdateRequired)): screen.open_notice('old' if isinstance(error,UpdateRequired) else 'offline')
                        elif str(error) == 'Server rejected the player token': screen.open_notice('access')   # no login that works: unsaved play
                        else: screen.error = str(error)
            finally: screen.close()
            if unsaved:
                SAVE = offline_save
                start_offline_game(config,SAVE)
        if not remote:   # offline play and the testing tools: one copy of the game at a time on this save
            SAVE.parent.mkdir(parents=True,exist_ok=True)
            instance_file = SAVE.with_suffix('.lock').open('a')
            try: platforms.lock(instance_file)
            except OSError: raise RuntimeError('Riftdogs is already running for this save. Close it before starting another copy.')
        if '--grant-test-credits' in sys.argv:
            index = sys.argv.index('--grant-test-credits')
            if index+1 >= len(sys.argv): raise ValueError('Specify the testing credit amount.')
            grant_testing_credits(int(sys.argv[index+1]))
            return
        if display is None: display = Display()
        game = Game(display)
        stations.warm()   # once, before play: the first station seen in flight would otherwise stall a frame
        game.checkin = client
        game.unsaved = unsaved
        if remote:
            game.remote_save = remote
            from presence import PresenceClient
            presence = PresenceClient(remote,game.comms)
            game.presence = presence
            from market import MarketClient
            game.market_client = MarketClient(remote)
            remote.market = game.market_client   # each save upload waits for the trades it reflects
            remote.start()
            game.checkpoint()
        last = time.monotonic()
        frames = 0
        while game.running:
            now = time.monotonic()
            dt,last = min(0.05,now-last),now
            for kind,key in display.events():
                if kind == 'quit': game.request_exit()
                elif kind == 'blur':
                    game.keys.clear()
                    game.release_mouse()
                elif kind == 'text': game.text_input(key)
                elif kind == 'clipboard': game.handle_clipboard(key)
                elif kind == 'click': game.click(*key)
                elif kind == 'mouse_up': game.release_mouse()
                elif kind == 'down':
                    game.keys.add(key)
                    game.keyboard(key)
                elif kind == 'ctrl': game.keyboard(key, ctrl=True)
                else: game.keys.discard(key)
            game.update(dt)
            game.draw()
            frames += 1
            if '--smoke-test' in sys.argv and frames >= 5: break
            time.sleep(max(0,1/60-(time.monotonic()-now)))
    except (OSError,RuntimeError,ValueError) as e:
        print(f'Unable to start: {e}',file=sys.stderr)
        sys.exit(1)
    finally:
        if remote and game: game.checkpoint()
        if display: display.quit()
        if presence: presence.close()
        if game is not None and game.market_client: game.market_client.close()
        if client: client.close()
        if remote:
            remote.close()
            print(remote.status)
        if instance_file: instance_file.close()
        if scratch: scratch.cleanup()


if __name__ == '__main__':
    main()
