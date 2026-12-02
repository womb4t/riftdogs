# Riftdogs

A living galaxy you trade in. An original space trading game for **Linux**, macOS and Windows. Version **0.20.7**.

- **Online:** a shared galaxy and market, other skippers on your scanner, the Relay's news and payment codes. The official server saves your progress.
- **Offline:** its own game, saved on this computer. It never counts towards your online game.
- The game must go online once to get your pilot number. Every copy checks in with its email and install ID ([PRIVACY.md](PRIVACY.md)).
- Rules of play: [TERMS.md](TERMS.md). Plans: [ROADMAP.md](ROADMAP.md).
- Trade rules come from the **Sovereign Trade Assembly (STA)**; its Galactic Council runs the economy.

## Install

### Omarchy

```bash
git clone https://github.com/womb4t/riftdogs.git
cd riftdogs
bash install.sh
```

Then search your app launcher for **Riftdogs**. Missing dependencies come from `omarchy pkg add` (may ask for your password); the game itself installs without sudo. The Linux line below works too.

### Linux

Ubuntu, Debian, Mint, Pop!_OS, Fedora, Arch, Manjaro, EndeavourOS, openSUSE and relatives. In a terminal (Ctrl+Alt+T):

```bash
curl -fsSL https://raw.githubusercontent.com/womb4t/riftdogs/main/install-linux.sh | bash
```

- Installs to `~/.local/share/riftdogs/`, with **Riftdogs** in your app menu. Run it as yourself, not root.
- Missing packages come from apt, dnf, pacman or zypper; only that step uses sudo.
- Run it again to repair or update. Saves and settings are kept.

| Distribution | Packages added when missing |
|---|---|
| Debian, Ubuntu, Mint, Pop!_OS | `python3 libsdl2-2.0-0 libsdl2-ttf-2.0-0 fonts-dejavu-core` |
| Fedora | `python3 SDL2 SDL2_ttf dejavu-sans-mono-fonts` |
| Arch, Manjaro, EndeavourOS | `python sdl2 sdl2_ttf ttf-dejavu` (`sdl2-compat` if you have it) |
| openSUSE | `python3 libSDL2-2_0-0 libSDL2_ttf-2_0-0 dejavu-fonts` |

Other distributions: install Python 3.9+, SDL2, SDL2_ttf and a monospace font yourself, then run it again. Steam Deck: not yet (read-only system; a Flatpak is planned).

Uninstall: delete `~/.local/share/riftdogs` (holds your offline `save.json`: copy it first) and `~/.local/share/applications/riftdogs.desktop`. Delete `~/.config/riftdogs` to remove settings and login.

### macOS

Nothing to install first, no password. In Terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/womb4t/riftdogs/main/install-mac.sh | bash
```

Installs `~/Applications/Riftdogs.app` (Launchpad, Spotlight) with a private Python and SDL2, all checksum-pinned except the release itself. Intel and Apple Silicon. Run again to repair or update; saves are kept.

### Windows

Windows 10 or 11, 64-bit. No administrator rights. In PowerShell (Start, type `powershell.exe`, Enter):

```powershell
irm https://raw.githubusercontent.com/womb4t/riftdogs/main/install-windows.ps1 | iex
```

Installs to `%LOCALAPPDATA%\riftdogs\` with a private Python and SDL2 (checksum-pinned except the release), and adds **Riftdogs** to the Start menu. Settings and login: `%APPDATA%\riftdogs\`. Run again to repair or update; saves are kept.

Uninstall: delete `%LOCALAPPDATA%\riftdogs` (holds your offline `save.json`: copy it first) and `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Riftdogs.lnk`. Delete `%APPDATA%\riftdogs` to remove settings and login.

## Update

- **Signed:** the game installs only releases signed with the Riftdogs release key ("This update isn't signed by Riftdogs.").
- **Asks first:** at start, `UPDATE vX.Y.Z IS READY. Install it before you play?` Update now (Enter/U) installs and restarts; Not now (N/Esc) plays this version and asks again next launch. Saves are kept. Failures go to `update.log` beside your save.
- Checks run once a day and fail quietly offline. Turn off with `--no-update-check` or `RIFTDOGS_NO_UPDATE_CHECK=1`.
- From the very first version, run once in your checkout: `git pull --ff-only && bash install.sh`.
- By hand: quit, then `python3 update.py` in your checkout, or `python3 "${XDG_DATA_HOME:-$HOME/.local/share}/riftdogs/update.py"`. It stops on local edits or divergent history and never resets your work.

## Play

The splash screen has **Play now** and **Connection settings**. Play now plays online once you're let in and the server answers (the first time, you pick your skipper name). Otherwise it offers **Play offline**, which shows `OFFLINE GAME` while you play.

You start docked with 400 credits, a full 20,000-litre tank, a burst laser, two AGMs (Autonomous Guidance Missiles) and a 32-crate hold (four 8-crate pods; Extended Cargo Pods make it 40). Buy cheap, sell where it's scarce: food from agricultural Halvora sells well on industrial Corvant. Keep credits for fuel and repairs.

### Keys

| Where | Keys |
| --- | --- |
| Anywhere | 0 home; 1 Nav; 2 VMS; 3 Money; 4 Menu; 5 comms panel (Ctrl+5 full comms page); 6 statement; 7 cargo; 8 engineering; 9 help; Ctrl+0 feedback. Press again to go back |
| General | Backspace back; ` menu; - notes; Ctrl+N quick note; Ctrl+M full screen; Esc saves and closes |
| Station | Up/Down select; B buy; S sell; U outfitting; J jobs; L requests departure, L again launches |
| VMS (2) | F fuel; K sell fuel; R repair; U outfitting; D licence; N rename; L launch |
| Money (3) | B bank/storage; X Crymto exchange; R payment codes; F pay fines; J jobs; T statement; E money report |
| Flight | Arrows steer; W accelerate; S brake/reverse; Q/E roll; F front/rear view |
| Weapons | Space fire; V cycle lasers; M missile; L mine |
| Kit | D autopilot; J jammer; K cloak; O collect ore |
| Radio | R docking clearance; N hail; Ctrl+E distress; Ctrl+H Herbert; Ctrl+T report a name |
| Beacons | Ctrl+S station; Ctrl+P planet; Ctrl+R asteroid; Ctrl+U sun |
| Steering | Y (or Ctrl+G) approach guidance; Ctrl+F fine steering; X silences the alarm; A turns it on or off |
| Map (1) | Arrows select; / search; C enter X,Y; Tab free cursor; I profile; Enter locks course |
| Travel | Hold H 3 s for hyperspace; T cruise (T again cancels) |
| Cockpit | [ and ] turn the seven middle pages; \ jumps to the one lit red; Tab cycles ship targets |
| Comms (5) | Enter types and sends; Tab changes channel; P priority |

The mouse works everywhere: rows, buttons, map, scanner. In flight, **Actions** has Fly, Nav, Fight and Safety tabs. Quit is the first item in 4 Menu.

### First steps

- **Herbert**, an old hauler, offers to show new skippers the ropes on their first trip. Call him with Ctrl+H or 5 for your first three trips. He works offline.
- **Trade Dog Licence** (VMS, D): nine skills are scored as you play. Herbert has four short lessons; Examiner Varga of the STA sets a check flight (launch, fly to a beacon without the jump drive, answer a staged distress call, dock against the clock). Online pilots get the licence under their ship number, with a card and a QR code. Herbert retires once you're licensed.
- **Names:** your pilot number is your identity. Pick a skipper name once; others see it with your number. Rename at VMS, N: 500 cr, once a week, first one free.
- **Stranded?** Station jobs (J) pay 15-40 cr for a short shift, with daily limits per station.

### Docking

- Dock at either end of a station, within 30° of the port's axis.
- Press **R** within 10,000 m for clearance (lasts 120 s). Fly in at speed 1-25, centred and with roll error under 14°.
- No clearance near the lane: warnings, then hostility after 20 s. Shooting a station brings a 150 cr fine and its police. Hostility cools after 30 minutes away.
- Regulated stations refuse pilots with 100+ cr of fines; Lawless and Wartorn ports don't. Lawful stations patrol 5,000 m around themselves.
- The **Autopilot** (D, mech level 7+) flies you in from anywhere in a system. It switches off under attack.

### Trading, kit and mining

BUY is what you pay, SELL what you get. Stock is finite. Cargo slows the ship and burns more fuel.

- Kit depends on the local mech level. S sells kit back for half price. A rear laser mount costs 600 cr (mech level 4+).
- Repeat B or S on one cargo to keep one price for the deal. Contraband is marked `*`: regulated stations confiscate it and fine you.
- **Crymto (CYM):** contraband sales pay in it. It survives ship loss and salvage. Back to credits costs 20-40% depending on government (Lawless and Wartorn cheapest, Self Determined States and Corporations dearest).

NEWCOMER CHARTER: until you reach Operator rank, legal sales at Halvora, Meridel and
Brennix pay half your profit again (up to 40 cr a crate), and Charter patrols turn
many pirates away there. It ends at Operator; the core worlds pay more after that.

N negotiates a one-crate contraband sale for clean credits at a 15% discount
(review the offer and press Y to accept). Every station has a Crymto exchange
(Money, X). Credits -> Crymto costs 10%.

Mining: A finds an asteroid; V selects an Asteroid Energy Weapon; fire until it breaks. With an ECS, fly within 260 m at speed 50 or less and O collects a crate of ore. Ordinary lasers yield no ore.

### Fuel and travel

- Hyperspace: hold H for 3 s; releasing cancels free. Costs `(1.2 × distance + 0.2) × 2,500` litres.
- Cruise (T): slower and cheaper, `0.25 × distance × cargo mass factor × 2,500` litres.
- F at a station refuels. An ECS scoops fuel 150-500 m from the sun at speed 10-60; leave before heat reaches 90%.

### Distress and rescue

Press **Ctrl+E** in flight. No payment without your acceptance.

Within **5,000 m** of a station that accepts you, the **Galactic Recovery Accord** takes **25% of your credits and crates** (rounded up), shown before you accept. Equipment is never taken.

Elsewhere, robot salvagers quote; N negotiates (never below 25%).

### Maintenance and engineering

- Each departure adds wear (`1 + 0.025 × crates aboard`). Service (R, docked) fixes hull and wear: 0.25 cr a wear point, 0.35 cr a hull point.
- After four departures without service, or with the hull under 80%, each departure risks a breakdown; the engineering and departure screens show the risk.
- A breakdown stops the drive; weapons and the distress radio still work.

- Engineering (8): train levels 1-5 docked (200 to 3,200 cr). Field repairs cost 15 cr a try; failures wait 30 real minutes, doubling each time.
- Help disabled ships: within 350 m, speed 30 or less, then engineering, H.

### Bank and storage

Docked, press **3** then **B**.

- The bank holds credits off-ship; salvage never takes them.
- Station bays hold cargo: rent **40 crates for 50 cr (7 real days)** or buy **100 crates for 750 cr**.

- Store or retrieve one crate at a time. A lapsed rental still lets you take cargo out.
- Each bay belongs to one station. Bays and bank money survive losing your ship, not starting a new pilot.

### Combat

- Pirates attack from ahead or astern. Mines arm after 1.5 s and can hit you too.
- Jammer (J) and cloak (K) cost fuel; firing drops the cloak.
- Destroying police raises your fine. Pay fines in Money, F.

### Saving and death

- The game saves every 2 seconds and on exit; quitting can't undo trouble. Dock before quitting: an undocked ship carries on while you're away.
- A destroyed ship stays destroyed. **R** recovers a starter ship for up to 100 bank credits; **N** starts a new pilot and resets everything.

## Comms and payment codes

- Online, your **ship number** (like `RD-4471`) is yours for good.
- **Channel 16** reaches your star system. Direct messages go to **contacts** and wait up to 30 days. Swap numbers docked together, in hailing range, or by typing one in.
- **Blocking** is silent. Reporting a message sends it to the server operator.
- **Payment codes** (online, docked; Money, R): create a code for 10 to 50,000 cr plus a 1% fee, or redeem one. Each pays once; unused codes refund after 7 days, without the fee.

## Your account

Connection settings (start screen) has **Remove my email** and **Delete my account**. Online progress is saved on the server. Offline play never counts online, and nothing from it is ever imported. A game that's too old is told to update.

## Files

- Online pilot copy: `riftdogs/servers/<server>/save.json`. Offline game: `riftdogs/save.json` (never sent to a server). Repair cooldowns: `engineering-<commander-id>.json` beside it.
- Game files: `${XDG_DATA_HOME:-~/.local/share}/riftdogs/` (Windows: `%LOCALAPPDATA%\riftdogs\`). Settings: `~/.config/riftdogs/connection.json`.
- Testing: with the game closed, `riftdogs.py --grant-test-credits 100000` adds credits to the offline save (backed up first).

## Development checks

```bash
python3 riftdogs.py --version
python3 riftdogs.py --self-test
python3 -m unittest -v test_game test_updater
SDL_VIDEODRIVER=dummy python3 riftdogs.py --smoke-test
```

`python3 riftdogs.py` runs without installing if SDL2, SDL2_ttf and a font are present.

## License

MIT. An original tribute, not a port of Elite; no original Elite code or assets are included.
