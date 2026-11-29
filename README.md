# Riftdogs

A living galaxy you trade in.

An original space trading game in Python for **Linux** (Omarchy, Ubuntu, Debian, Fedora, Arch, openSUSE and others), macOS and Windows. Trade, mine, fight robot pirates, smuggle contraband and navigate a small wireframe universe. Current version: **0.20.0**.

Play online in a shared living galaxy: other skippers' ships on your scanner, a shared market, the Relay's news ticker and payment codes. Online play uses the official Riftdogs server, which saves your progress. Offline play (**Play now**) needs no account and is its own game, saved on this computer, that never counts towards your online game; every copy of the game checks in with its email and install ID (see [PRIVACY.md](PRIVACY.md)). Shared combat is a future project. The phased development plan is in [ROADMAP.md](ROADMAP.md).

The game's trade rules come from the **Sovereign Trade Assembly (STA)**, the galaxy's parliament; its Galactic Council runs the economy within them.

**Privacy and terms:** [PRIVACY.md](PRIVACY.md) says what the online server keeps, and [TERMS.md](TERMS.md) sets the rules of play. Under Connection settings you can remove your email or delete your account yourself.

## Install on Omarchy

```bash
git clone https://github.com/womb4t/riftdogs.git
cd riftdogs
bash install.sh
```

Open your application launcher and search for **Riftdogs**. The splash screen has one **Play now** button and **Connection settings**. Play now plays online when online play is available and you've been let in (the first time, it asks you to pick your galaxy name). Otherwise it plays offline: a separate game saved on this computer, which never counts towards your online game.

The installer uses `omarchy pkg add` only for missing dependencies: Python, SDL2 compatibility libraries, SDL2_ttf and a font. A dependency installation may ask for your password in the terminal. The game installs for your user without sudo. No pip packages are required.

The native window supports Hyprland tiling, resizing and 3 fullscreen. No compositor configuration changes are needed.

The one-line Linux install below works on Omarchy too.

## Install on Linux

Ubuntu, Debian, Linux Mint, Pop!_OS, Fedora, Arch, Manjaro, EndeavourOS, openSUSE and their relatives. Open a terminal (Ctrl+Alt+T on most desktops) and paste:

```bash
curl -fsSL https://raw.githubusercontent.com/womb4t/riftdogs/main/install-linux.sh | bash
```

The installer downloads the latest release and installs it for your user under `~/.local/share/riftdogs/`, with **Riftdogs** in your app menu. The game uses your distribution's Python 3, SDL2, SDL2_ttf and a monospace font (DejaVu Sans Mono). When one is missing, the installer adds them with your package tool (apt, dnf, pacman or zypper), which may ask for your password; that is the only step that uses sudo. Run it as yourself, not as root. Running it again repairs or updates the install; saves and settings are kept.

| Distribution | Packages it installs when missing |
|---|---|
| Debian, Ubuntu, Mint, Pop!_OS | `python3 libsdl2-2.0-0 libsdl2-ttf-2.0-0 fonts-dejavu-core` |
| Fedora | `python3 SDL2 SDL2_ttf dejavu-sans-mono-fonts` |
| Arch, Manjaro, EndeavourOS | `python sdl2 sdl2_ttf ttf-dejavu` (`sdl2-compat` if you have it) |
| openSUSE | `python3 libSDL2-2_0-0 libSDL2_ttf-2_0-0 dejavu-fonts` |

On any other distribution, the installer lists what the game needs and changes nothing: install Python 3.9 or later, SDL2, SDL2_ttf and DejaVu Sans Mono (or another monospace font) yourself, then run it again. The Steam Deck's system is read-only, so it isn't supported yet; a Flatpak is the plan.

To uninstall, delete `~/.local/share/riftdogs` (this also deletes your offline save, `save.json`: copy it somewhere first to keep it) and `~/.local/share/applications/riftdogs.desktop`. Delete `~/.config/riftdogs` too to remove your settings and login.

## Install on macOS

Nothing else to install first: no Xcode tools, git, Homebrew or Python. In Terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/womb4t/riftdogs/main/install-mac.sh | bash
```

The installer downloads the latest release, a private Python and the official SDL2/SDL2_ttf frameworks (all checksum-pinned except the release itself), and puts them inside `~/Applications/Riftdogs.app`, which opens from Launchpad or Spotlight with its own Dock icon. It works on Intel and Apple Silicon Macs and needs no password. Running it again repairs or updates the app; saves are kept.

## Install on Windows

Windows 10 or 11, 64-bit. Nothing else to install first, and no administrator rights. Open PowerShell (Start, type `PowerShell`, press Enter) and paste:

```powershell
irm https://raw.githubusercontent.com/womb4t/riftdogs/main/install-windows.ps1 | iex
```

The installer downloads the latest release, a private Python and the official SDL2/SDL2_ttf DLLs (all checksum-pinned except the release itself) into `%LOCALAPPDATA%\riftdogs\`, and adds **Riftdogs** to the Start menu. Running it again repairs or updates the install; saves and settings are kept. Settings and your login live in `%APPDATA%\riftdogs\`.

To uninstall, delete the `%LOCALAPPDATA%\riftdogs` folder (this also deletes your offline save, `save.json`: copy it somewhere first to keep it) and the Start menu shortcut, `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Riftdogs.lnk`. Delete `%APPDATA%\riftdogs` too to remove your settings and login.

## Update

**Updates are signed.** Since 0.10 the game only installs releases signed with the Riftdogs release key, and refuses anything else with "This update isn't signed by Riftdogs." Nothing is installed unless the check passes.


**The game asks before updating, and waits for your answer.** When the installed game starts and a newer release is out, it shows `UPDATE vX.Y.Z IS READY. Install it before you play?` with two buttons, and nothing else on the start screen works until you choose. Update now (Enter or U, or click) installs it and restarts into the new version; Not now (N or Esc, or click) plays the current version and the game asks again next launch. `--offline` launches show the same question before the game opens. Linux, macOS and Windows behave the same. Saves are preserved. If an update cannot be installed, the start screen says so, the current version stays playable and the details are written to `update.log` beside your save.

**Upgrading from the first version:** it predates update notices. From your existing checkout, run this once:

```bash
git pull --ff-only
bash install.sh
```

**From 0.2.0 onward:** the game checks the official GitHub release once per day in a background thread. When a newer version is available, it shows an update notice. The menu (**`**) shows the installed version and instructions. Checks time out quietly offline; no account, telemetry or mandatory connection is required. Disable checks with `--no-update-check` or `RIFTDOGS_NO_UPDATE_CHECK=1`.

To apply an update yourself, quit the game and run from your checkout:

```bash
python3 update.py
```

Or run the installed updater:

```bash
python3 "${XDG_DATA_HOME:-$HOME/.local/share}/riftdogs/update.py"
```

The updater checks the official origin and clean `main` branch, fetches, fast-forwards and reruns installation. It stops on local edits, untracked files or divergent history; it never resets your work. Keep the original checkout available. If you move or delete it, clone again and reinstall. Saved progress is preserved.

## Play

You start docked with 400 credits, a full 20,000-litre fuel tank, a burst laser, two AGMs (Autonomous Guidance Missiles) and a 32-tonne hold: four 8-tonne cargo pods. Extended Cargo Pods enlarge them to 10 tonnes each (40 tonnes). Food is cheap on agricultural Halvora and more valuable on industrial Corvant. Industrial exports tend to sell well on agricultural worlds. Keep enough credits for fuel and repairs.

| Screen | Controls |
| --- | --- |
| Screens (from anywhere) | 0 home (market or cockpit); 1 Nav; 2 VMS; 3 Money; 4 Menu; 5 comms panel (Ctrl+5 full comms page); the page's Distress tab acknowledges DSC alerts; 6 statement; 7 cargo (what's aboard and where it sells best, docked or in flight); 8 engineering; 9 help; Ctrl+0 feedback. Press again to go back. Buttons for 5–0 run down the right-hand side |
| Station | Up/Down select; B buy; S sell; U outfitting; L requests departure clearance, then L launches once granted |
| VMS (2) | F buys a full fuel refill; K sells fuel; R repairs hull; U outfitting; L launch |
| Outfitting | Up/Down browse; B or Enter buy and fit; U returns to market |
| Money (3) | B bank and storage; X Crymto exchange; R payment codes; F pay fines; J station jobs; T statement |
| Bank/storage | D deposit money, W withdraw; S store selected cargo, T retrieve; R rent, B buy bay |
| Flight | Arrows steer; W accelerate; S brake, then reverse; Q/E roll |
| View | F toggles front/rear view; Space fires the current view’s fitted laser |
| Weapons | Space fires selected laser; V cycles installed lasers; M fires a missile; L lays a mine |
| Equipment | D autopilot; J signal jammer; K phase cloak |
| Safety and radio | R requests docking clearance; N hails a disabled ship; Ctrl+E distress/recovery; 8 engineering and training |
| Local beacons | Ctrl+S station; Ctrl+P planet; Ctrl+R asteroid/ore; Ctrl+U sun; O collects nearby ore |
| Steering aids | Ctrl+F fine steering; Y (or Ctrl+G) approach guidance; X silences the alarm |
| Galaxy map (1) | arrows select planet; / searches names; C enters X,Y; I planet profile |
| Free map cursor | Tab switches between planet selection and coordinate cursor; arrows move cursor |
| Course/travel | Enter locks course; hold H for 3 seconds to enter hyperspace; T interstellar cruise; T in cruise cancels |
| Scanner | Click a ship contact to select it; Tab cycles ship targets |
| Comms panel (5) | Enter types a line, Enter sends, Tab changes channel, Backspace on an empty line stops typing (Esc still saves and closes) |
| General | Backspace back; ` menu; Ctrl+N quick note; Ctrl+M full screen; Esc saves and closes |

**New pilots:** an old hauler called Herbert appears on screen and offers to show brand-new skippers the ropes: say yes and he talks you through your first trip, in a panel while docked and a small card in flight. Say no and he leaves you to it. Call him with Ctrl+H or 5 (comms) for your first three trips; if you said no, he offers again when you call him docked. He works offline.

**Trade Dog Licence:** in VMS (2) press D. Nine logbook skills (Trading, Jump flight, Non-jump flight, Combat, Mining and scooping, Views, Rescue, DSC and Comms) are scored quietly as you play. Herbert has short lessons for four of them, and Examiner Varga of the Sovereign Trade Assembly sets a check flight: launch and take radio station control, fly to a marker beacon without the jump drive, answer a staged distress call on DSC, then dock against the clock. Online pilots are issued the licence under their ship number. The card shows a QR code linking to riftdogs.com/pilot/ and your number, reputation stars, and which parts other pilots may see. Herbert retires once you're licensed.

**Skipper names and the STA registry:** your pilot number is your identity. New pilots choose a skipper name once (the join form, sign-up, or the first-login name screen). Other pilots see your name and pilot number; the Target page and comms contacts also show former names with STA dates, and Ctrl+T reports a name. To rename, dock, then VMS (2), then N: 500 cr, once a week, and the first name is free. Menu → Alarm sound switches the alarm On or Off (warnings still show).

### Mouse controls

Mouse selection is available throughout the game: click commodity/equipment rows, then the buy/sell/fit buttons; click planets or empty coordinates on the map; click scanner contacts; select rescue offers and use the accept/negotiate/refuse buttons. Screen buttons cover departure, docking, station services, training, repair, travel and returning from menus. Search and coordinate fields still support normal keyboard text entry; clicking the map selects a destination without typing.

Press **9** for the pilot handbook: clickable tabs, starting with a Keys page, with control cards rather than a text wall. Left/Right switches pages. In flight, click **Actions** for a compact cockpit panel with **Fly**, **Nav**, **Fight** and **Safety** tabs. Hold a movement, roll or fire button to keep it active; releasing the mouse stops that input. Hold **Hold jump** for the same three-second hyperspace countdown as H. A click can also use weapons, jamming, cloaking, beacons, the radio and engineering. **FS** toggles fullscreen; **X** quits or **<** goes back from a modal screen. Losing window focus releases held inputs.

### Docking and departure clearance

L first checks fuel and the locked destination's jump requirement, including a conservative local-approach reserve. An empty/low tank or insufficient destination fuel opens a warning: refill, cancel, or explicitly proceed. The warning can be overridden; it is not a mandatory refuelling purchase.

After requesting departure, wait two seconds for clearance, then press L (or click Launch) to leave. Cancelling keeps you docked.

Before docking, press **R** or use **Radio R** in Actions. Station control responds after two seconds if within 10,000 metres. Clearance lasts 120 seconds. An autopilot requests clearance automatically. Regulated stations refuse pilots with outstanding fines of 100 credits or more; Lawless and Wartorn ports still accept them. Profiles show the current docking policy for your pilot. Departure from a station where you are already docked remains permitted.

Fly through the rotating entrance at speed **1–25**. Centre within **14 metres horizontally and 6 metres vertically**, measured in the slot's frame, and use Q/E to keep the slot horizontal within about nine degrees. The cockpit reports roll error. Begin braking early, especially with a loaded hold. A station collision damages shields and hull.

Without valid clearance, even a geometrically correct entry will be rejected as a collision. A purchased autopilot (D) flies you in from anywhere in a system: it turns to the station, flies to the port's approach point 2,500 metres out at up to 120 m/s, steering round the planet, the station and other ships, requests clearance, lines up and docks. Left on when you jump, it takes over on arrival. It won't fly you into a fight: an attacking pirate or police ship switches it off ("Autopilot off: under attack."), and it stays off until you press D again. Refused clearance, it waits at the approach point and says why. D or any flight control hands the ship back to you at its current speed and heading.

### Trading, equipment and mining

Buy and sell quotes are separate: BUY is what you pay, SELL is what you receive. Station stock is finite and saved. Cargo reduces top speed, turning rate, acceleration and braking, and increases fuel consumption. Extended Cargo Pods raise the hold from 32 to 40 tonnes.

Outfitting availability depends on the local mech level. You can buy an energy laser, high energy combat weapon, asteroid energy weapon, missiles, mines, an ECS, a shield generator, an autopilot, jammer or cloak. Front lasers can be switched with V. A rear laser mount costs 600 credits at mech level 4 or above and comes with a burst laser. Press F for rear view, then Space to fire it; V in rear view moves any laser you own to the rear mount (each bought laser sits on one mount at a time; the burst laser fits both). No mount means no rear firing. Rear view does not change your ship’s course or flight controls. Ammunition must be replaced; the AGM rack holds six and the mine rack four. Browse down to see all equipment.

Use A to find an asteroid, select a purchased asteroid energy weapon with V, and fire until it breaks up. Approach the fragments at speed 50 or below. With an ECS fitted, O collects one tonne of ore within 260 metres; sell ore at a station. Ordinary lasers do not yield ore.

### Navigation and fuel

Every planet has galactic coordinates and a searchable profile showing economy, government, mech level, population and diameter. Search with / and press Enter to lock the first match. C accepts an arbitrary coordinate such as `4.5,6.2`, within 0–10 on both axes. The locked waypoint appears in navigation and is saved when docked.

The map shows both travel choices for your current load:

- **Hyperspace:** hold H continuously for a visible three-second countdown, followed by a 1.6-second star-stream transition and arrival banner. Releasing H or leaving the cockpit before ignition cancels without spending jump fuel. Fuel is rechecked and deducted at ignition. Normal flight and threats continue during charging. Jump cost is `(1.2 × distance + 0.2) × 2,500` litres of fuel.
- **Cruise:** `45 × distance × cargo mass factor` seconds of game time, costing `0.25 × distance × cargo mass factor × 2,500` litres of fuel. T cancels at your current coordinates.

The cockpit has a top-down scanner: your ship is white at its centre, front is toward the top, pirates are red, police/planets blue, and the station green. Its radius is 2,500 metres, with more distant contacts clamped to the rim. Click a ship dot or press Tab to select it; the selected ship gains a gold scanner ring and a pink cockpit marker. Click the station/planet to select its local navigation beacon.

The active navigation destination has a gold dot/bracket when visible and an edge arrow when outside the view. Rearward targets are labelled “BEHIND: 4”; toggle rear view to see them. A remote locked galaxy waypoint shows a compass course; H/T travels between galactic coordinates. Once there, local beacons guide normal flight toward the station, sun, planet or ore. Steering in local space does not change galactic coordinates.

These are game-scale distances/timings. Local flight also consumes fuel. The 20,000-litre tank does not guarantee the longest jump it could make on paper. Low reserves trigger a warning; fuel can run out. F at a station buys a refill at 0.8–2.0 credits per 1,000 litres (sold in 2,500-litre measures), independently of hull repairs. Scoops can gather fuel near the sun: Ctrl+U selects its beacon, skim within 500 metres at speed 10–60, and retreat before heat reaches 90. Empty-space coordinates have no station or services. If stranded without a viable fuel source, press Ctrl+E to request rescue and review salvage terms.

### Distress calls, salvage and rescue

Press **Ctrl+E** in flight or cruise, or click Distress. A call stops cruise and opens recovery offers. Broadcasting reveals a cloaked ship. Calls have a 60-second in-flight cooldown; declining an offer takes no payment.

Within **5,000 metres** of a station that accepts your pilot, the **Galactic Recovery Accord** charges a fixed **25% of credits AND cargo tonnes**, rounded up and capped at what you hold. The screen lists the exact cash amount and each cargo item claimed before you accept. Equipment is not part of the salvage claim.

Beyond coverage, or where local authorities refuse a wanted pilot, three robot salvagers quote independent percentages. Select an offer, press N or click Negotiate to counter up to twice per rescuer, and accept or refuse the resulting terms. Private quotes can be reduced but never below 25%. No payment occurs without acceptance.

Accepting applies the claim once, tows you to an accepting station, fills the fuel tank, stabilises hull to at least 25%, and docks/saves. Existing equipment is preserved; remaining damage still needs repair. Station customs may confiscate illegal cargo separately. A pilot with no credits/cargo is still rescued, with a zero salvage claim. Wanted pilots are routed to a port that will admit them.

### Maintenance and engineering

Each actual station departure adds `1 + 0.025 × cargo tonnes` maintenance wear and increments flights since service. Routine service costs 0.25 credits per wear point; hull work costs 0.35 credits per missing hull point, with the combined quote rounded up once. A healthy ship has no neglect breakdown risk on its first four departures after service; damaged hulls below 80% still carry risk. Once the ship is neglected (at least five departures, or hull below 80%), each departure rolls a breakdown chance that increases with wear, flight count and existing hull damage. The engineering screen and departure screen show the next-flight risk. A breakdown stops the drive and disables cruise/hyperspace; weapons and the distress radio remain usable. Station **R / Service** repairs hull and resets wear and the flight counter, charging for both damage and wear. Travelling or being towed between systems does not count as an extra departure.

Press **8 / Skills** for engineering. Buy levels 1–5 at a station for 200, 400, 800, 1,600 and 3,200 credits. Higher skill improves field-repair probability, hull restoration and wear reduction. Parts cost **15 credits per attempt**. Field repairs can clear a breakdown and repair your own ship; station servicing remains more thorough.

Disabled robot ships sometimes appear in local space. Select their gold scanner contact (or cycle targets with 5), get within **350 metres** and slow to **30 or less**. In engineering, choose Help target / H to attempt assistance. Success earns a crew payment; failure uses the same repair cooldown as working on your own ship. Repair parties cannot work with an active hostile present.

A failed attempt imposes a **real-time** wait: **30 minutes, then 60, 120, 240…** for consecutive failures. A successful attempt resets the failure sequence. Cooldowns are tied to the skipper and stored immediately in an engineering ledger, so restarting or reloading the previous station save does not skip the wait. A new pilot has a separate identity. Field-repair outcomes, cargo and crew rewards are retained by the live autosave and on exit. There is no need to wait out a cooldown to call for distress rescue.

### Bank and station storage

Press **3** then **B**, or click **Bank / storage**, while docked. The galactic bank holds credits off-ship; select 10, 50, 100 or All, then deposit or withdraw. Deposited money is not part of a distress salvage claim. Cargo bays belong to individual stations: renting costs **50 credits for 40 tonnes for seven real days**, while buying costs **750 credits for 100 tonnes**. Owned capacity has no recurring rent in this version.

Choose a commodity, then store/retrieve one tonne. Expired rentals keep their contents and allow retrieval; renew or buy to deposit more. Buying a rented bay retains its cargo and increases capacity. A bay at one port cannot be accessed from another. Station cargo and bank money survive ship loss; N explicitly starting a new pilot resets all assets. This version stores cargo, not spare ship modules.

Owning/renting whole storage centres, collecting rent from other players, selling bays off-plan to fund a station, armed personal bases and fleets are recorded **future** features in [ROADMAP.md](ROADMAP.md).

### Collisions, announcements and quitting

Ships have swept collision checks: crossing a hull between frames still causes impact damage to both ships and a bounce. There is a brief contact cooldown to prevent repeated damage from one overlap. Critical warnings have a boxed announcement with a flashing border; text remains readable.

The game saves live flight/world state **every two seconds**, on major damage/threat events, on station transactions and on clean exit. It retains position, velocity, shields/hull, nearby contacts/mines, cargo, travel/autopilot state and death. Quitting no longer rolls back to the previous station. Only one running game may use a save at a time.

On rejoining an undocked ship, a bounded **offline catch-up simulation** advances elapsed time: the ship keeps moving, autonomous docking/travel can complete, threats can attack, fuel can run out, and the ship can be destroyed. Human control inputs are released, not replayed. The detailed offline simulation is limited to **40 minutes**; if still adrift after a longer absence, emergency recovery applies the station 25% salvage rate or a 50% private claim and tows to an accepting station. These local catch-up rules are an offline approximation, not an always-running multiplayer universe. Dock before quitting for a safe logout.

A destroyed ship stays destroyed across restarts. **R / Recover starter ship** explicitly obtains a replacement for up to **100 bank credits**, losing carried credits/cargo, fitted equipment and ammunition but retaining station storage, remaining bank funds and the pilot's training. **N / New pilot** resets everything. The future server will keep uncaptained ships in its live simulation, with reconnect attaching to the surviving ship or reporting its destruction; see the multiplayer roadmap.

### Combat, stealth and smuggling

Robot pirates can attack from ahead or astern; missiles and mines can help against pursuers. Mines arm after 1.5 seconds, persist for 75 seconds and detonate on hostile proximity. Their blast can damage the ship that deployed them. Robot pirates can deploy mines too.

The bought signal jammer (Z) disrupts targeting for eight seconds, costs 125 litres of fuel and has a 20-second cooldown. The bought phase cloak (K) prevents robot targeting while active, burns 30 litres of fuel a second and slows shield regeneration. Firing a laser or missile, or deploying a mine, drops the cloak. These are original game mechanics.

Narcotics and unlicensed arms are marked `*` in the market. Regulated stations may inspect arriving cargo, confiscate contraband and issue fines. Lawless and Wartorn worlds do not run these checks. Outstanding fines can attract robot police; destroying a police ship increases the fine rather than paying a bounty. Pay a fine at a station from Money (3) then F, if you can afford it.

## The communicator

Online, every ship has a **ship number** such as `RD-4471`. The server issues it, it belongs to your account, and it is never given to anyone else.

- **Press 5** for the comms panel beside the cockpit (or the market, when docked); **Ctrl+5** opens the full comms page, with the log, your contacts, distress alerts, missions and info. Backspace returns from the page.
- **Channel 16** reaches every pilot in the same star system. Direct messages go only to your **contacts**, wherever they are, and wait for them if they are offline (for up to 30 days).
- **Three ways to swap numbers:** offer yours to a pilot docked at the same station; offer it to a pilot in hailing range in flight; or type in a number you were given. A number becomes a contact when the other pilot accepts. Characters will introduce you to pilots in later releases.
- **Blocking** is silent: the other pilot is not told, and nothing from them reaches you. Unblock from the contacts list. You can also report a message, which the server operator reads.
- **Priorities** follow marine radio: Mayday (distress), Pan-Pan (urgency), Sécurité (safety) and routine. Press P with the panel open (or click the priority on its TO line) to step through them; after a Mayday or Pan-Pan it goes back to routine. Mayday and Pan-Pan calls carry your ship number and system automatically.
- During a solar flare, direct messages are held until it ends; channel 16 still works inside your system. Messages are plain text, 1 to 280 characters.

## Payment codes

Online and docked, press **3** (Money) then **R** to pay another pilot. **Create code** takes an amount (10 to 50,000 credits, plus a 1% fee) and gives you a code like `FH-ABCD-EFGH`, copied to your clipboard, to hand to the other pilot. **Redeem code** pays you the amount of a code you were given. Each code pays once; one nobody redeems is refunded to you after 7 days, without the fee. Payment codes need an online account and are not available offline.

## Your account and your data

Connection settings (from the start screen) has **Remove my email** and **Delete my account** (you type your pilot number to confirm). Invite codes are single-use and expire after 7 days. Online progress is saved on the server. Offline play is its own game, saved on this computer, and never counts towards your online game, and nothing from it is ever imported online. The game must go online once to get your pilot number. If your game is older than the server allows, it says so and tells you to update.

## Saves and files

Game files install under `${XDG_DATA_HOME:-~/.local/share}/riftdogs/` (on Windows, `%LOCALAPPDATA%\riftdogs\`). The launcher is in the same data directory under `applications/riftdogs.desktop`.

Your progress is saved on the server; the game keeps its copy of your online pilot in `riftdogs/servers/<server>/save.json`. The offline game is `riftdogs/save.json`; it never goes to a server. Per-skipper repair cooldowns are stored alongside a save as `engineering-<commander-id>.json`; back these up with the save. Live flight and station transactions save automatically, including clean exits and destruction. Original saves are migrated, preserving cash, cargo, equipment and location. The `_session` section records the current simulation for restart/catch-up. N on the death screen explicitly starts a new pilot and replaces all assets. Back up `save.json` before experimenting with it.

Remove installed code and launcher while keeping your save:

```bash
data_dir="${XDG_DATA_HOME:-$HOME/.local/share}"
rm -f "$data_dir/applications/riftdogs.desktop"
rm -f "$data_dir/riftdogs/riftdogs.py" "$data_dir/riftdogs/update.py"
rm -f "$data_dir/riftdogs/README.md" "$data_dir/riftdogs/LICENSE" "$data_dir/riftdogs/install-info.json"
```

## Development checks

```bash
python3 riftdogs.py --version
python3 riftdogs.py --self-test
python3 -m unittest -v test_game test_updater
SDL_VIDEODRIVER=dummy python3 riftdogs.py --smoke-test
```

You can run `python3 riftdogs.py` directly without installing. System libraries and a supported font still need to be present. Rendering uses system SDL2 and SDL2_ttf through Python ctypes.

## License

MIT. An original tribute, not a port of Elite; no original Elite code or assets are included. The galaxy is currently eight predefined planets, not the original's generated galaxies. Several flight and combat mechanics are deliberately simplified.

Approach guidance: Y (or Ctrl+G) toggles centring on the selected local navigation target ahead.
You retain throttle and roll control; arrows cancel guidance. It does not grant docking clearance.

Alarm: a flashing red ALARM bar and a beep warn of hostile ships, incoming fire, mines ahead,
rocks dead ahead and overheating. X silences it until that danger has passed.

Deal prices: pressing B or S repeatedly on the same cargo keeps one price for the whole deal.
Pick other cargo, switch between buying and selling, wait 10 seconds or leave, and prices catch up.

Money reports: Money (3) then E shows where your money came from and went (today, the last 7 days
or all time; LEFT/RIGHT), how you compare with the average skipper, and what to do about it.
The statement (Money then T, or 6) lists every payment and receipt: trades, kit bought and sold, fuel, service, bays, training, fines, bribes, rescue fees, jobs, bounties, the Crymto exchange and bank transfers, with money in, money out and your balance after each.
Outfitting: B buys and S sells the selected kit back for half price. The burst laser is built in.
Use H/T for remote galaxy destinations. Ctrl+F toggles fine steering (20% arrows and Q/E roll),
useful for docking. Mouse: Actions > Nav > Guide; Actions > Safety > Fine.

Docking allows +/-14 degrees of roll error. Slow station contact (speed 25 or below)
causes minor damage; high-speed impacts remain dangerous. Slot roll error stays visible after clearance.

Station defence: approaching the docking lane without clearance triggers warnings,
then hostility after 20 seconds. Stop outside the entrance, withdraw or obtain clearance
with R before escalation. If flying too close was your only offence and you have not
fired on the police, R radios them instead: pay your fines on the spot and they stand
down and clear you to dock (no money means surrender instead). Shooting the station
causes immediate hostility, a 150cr fine, revoked clearance and attacking police; that
cannot be settled by radio. Hostility at that station survives saving; leave for
another accepting port. Paying fines alone does not clear station hostility.

Arrows now turn the ship heading rather than sliding sideways. Objects and stars
move opposite your turn; forward thrust follows the new heading. I reduces turn
and roll rates for docking. The top-view radar follows cockpit roll and rear view:
ahead is up, behind is down, left/right match the view. The TARGET BEARING panel
shows a selected ship or navigation target relative to your nose: steer toward the
gold dot until it reaches the centre box. TURN cues show which arrow to use.

STRANDED AT A STATION? Press J or click Station jobs while docked.
Cargo handling (60s): 15-25 cr. Inventory checks (75s): 20-35 cr.
Workshop assistant (90s): 25-40 cr and 10 workshop XP. No fuel, equipment
or upfront money required. Choose a job and answer five tasks with 1/2/3
or the mouse. Payment arrives after the shift timer and tasks finish.
Mistakes reduce only the bonus. Leaving pauses work; saved shifts resume
when you reopen J, with no offline pay. Workshop practice adds at most five
percentage points to repair probability; engineering levels still require training.

Station jobs: use the top Jobs J button from the market, outfitter or bank.
On the job list click a job card or use Up/Down then Enter; 1/2/3 also works.

Mouse input uses SDL logical event coordinates directly, so buttons, map picks
and scanner selections stay aligned when the window is scaled or letterboxed.

Laser hits follow the visible hull outlines and stop at the nearest ship,
station or asteroid. Shooting a pirate in front of a station does not hit
the station too; stray shots that actually strike its hull remain hostile acts.
Incoming pirate/police fire shows a coloured beam and firing flash, or an
incoming-fire direction marker when the attacker is behind your view.

Station jobs now have daily limits at each station: 2-3 cargo shifts,
1-2 inventory shifts and one workshop shift. Boards refresh every 24 real
hours from first access, including time spent offline; unused shifts do not
accumulate. The board shows remaining shifts and the refresh countdown.
Accepting reserves a shift immediately; limits persist after reloading.
An unfinished shift can still be completed after the board refreshes.
Workshop shifts draw five questions from a pool of 30; answer positions are
shuffled. Cargo labels and inventory counts vary too. Existing active shifts
are preserved when updating.

Contraband rewards depend on the planet: industrial worlds are cheaper sources,
agricultural worlds pay more for narcotics, and frontier worlds have strong arms
demand. Lawless and Wartorn governments add an arms premium; Corporations add
some narcotics demand. Normal dealer spreads and customs risks still apply.

Detailed planet profiles: 1 opens the map; select a named planet and press I
or click Planet profile. View coordinates, government, population, size, mech level,
customs, docking access, station services and all commodity buy/sell prices.
Left/Right or Previous/Next browses profiles without changing your waypoint.
I or the Back button returns to the map. The main header shows your current system
name, economy and mech level (such as M5), with credits/kills below.

FEEDBACK: press Ctrl+0 (or Menu 4, Report a bug), choose Bug report or Suggestion,
then type a description and click Log report. Each report is saved as its own
entry and sent to the developers the next time this computer is online. Only your text,
game version, platform, screen and system are included; no save file is attached.

CRYMTO (CYM): contraband sales normally pay this separate account balance.
Crymto survives ship destruction and is exempt from salvage claims.
At Lawless and Wartorn ports Crymto pays for anything (goods, kit, fuel, service,
bays, training, fines) before credits. Elsewhere B buys legal goods with credits,
and contraband with Crymto first, credits covering any shortfall. Contraband's street
price carries the smugglers' premium, so it always costs more to buy than the same
dock pays: only a cargo run makes money.

NEWCOMER CHARTER: until you reach Operator rank, legal sales at Halvora, Meridel and
Brennix pay half your profit again (up to 40 cr a tonne), and Charter patrols turn
many pirates away there. It ends at Operator; the core worlds pay more after that.

PRICES hold steadier between stops: deliveries by other traders and station
production reach prices over about half an hour, so a margin you saw is mostly still
there on arrival. Your own buying and selling moves prices at once.
N negotiates a one-tonne contraband sale for clean credits at a 15% discount
(review the offer and press Y to accept). Every station has a Crymto exchange
(Money, X). Credits -> Crymto costs 10%.
Crymto -> credits costs 20% at Lawless and Wartorn ports, 30% under Autocratic, Collective or
League rule and 40% under Self Determined States and Corporations, where a
compliance check (more likely where police are well funded) can freeze half the
amount and add a 10% fine.
Conversion previews show net proceeds before you choose to convert. Exchange
proceeds round down to whole units. Smuggling demand prices include room
for these fees; route choice still matters.

Departure checks warn if a locked destination will refuse docking or has no station.
Each station has six police ships, with reserve counts in its planet profile.
Reserves and defeats persist after reloading and do not refill automatically.
Destroying all six permits docking despite hostility/fines, but station lasers
warn for 15 seconds before firing within 2500m. Withdraw or dock promptly.
The ECS collects fuel at 150-500m from the sun, speed 10-60. Shields slow heating;
above 70% heat radiation drains them, and hull damage follows shield failure.
90% is the thermal danger limit. Shields do not recharge inside the solar zone;
move beyond 600m to cool down and recharge.
For testing only, close the game then run riftdogs.py
--grant-test-credits 100000. It changes the offline game's save
(which never counts online). It backs up the save and adds credits without
altering fines, Crymto or ship position. Multiplayer grants will require server admin authority.

MONEY AND NOTES: 3 opens Money for bank/storage, Crymto exchange, fine payments
and payment codes. Payment codes (R) work online, docked at a station: Create
code takes an amount (10 to 50,000 cr, plus a 1% fee of at least 1 cr) and
gives you a code like FH-ABCD-EFGH, copied to the clipboard, to give to another
pilot (creating needs an account a day old and Greenhorn rank); Redeem code
pays you the amount of a code you were given (lower case,
spaces and a missing dash are fine). The server issues and settles every code;
each pays once, and an unused one is refunded to its sender after 7 days,
without the fee. Press - or click Notes for a saved personal
notepad; typing appends text, Enter adds a line, arrows/Earlier/Later scroll,
and Save notes or returning records changes. Notes survive ship loss.

CONTROLS: the top bar on every screen carries the number keys: 1 Nav, 2 VMS, 3 Money, 4 Menu, 5 Comms,
6 Logs, 7 Cargo, 8 Engineering, 9 Help (0 is Home). Quit is the first item in 4 Menu, which also groups Controls,
Notes, reporting, updates and fullscreen. The grave/backtick key opens
Menu; arrows and Enter select items, Back returns. Escape always saves and closes. In flight the middle screen
has seven pages (Docking, Target, Comms, Nav, Cargo, Market, Combat): [ and ] turn them, and \ jumps to the
one that is lit red because it needs you. Stations have a port at each end; dock at either one, within 30° of
the port's axis. The flight-only
Controls button under the ship outline opens Flight/Nav/Combat/Safety mouse controls. Buttons
use consistent 32px targets, clear labels and context-specific actions.

Open Money (3) then Station jobs (J) to earn credits. Jobs return to Money.

VMS (Vessel Management System) is in the top bar, alongside Money and
Navigation. 2 opens VMS: check hull/shields, fuel/heat, cargo/mass, maintenance,
weapons and fitted equipment. While docked, buy fuel, service, fit equipment,
train engineering and launch from VMS. In flight, view status and open field
engineering; station facilities stay unavailable until docking. Money (3) is
also viewable in flight, with financial services restricted to stations.
Nav (1) opens the galaxy map; its map, search and planet profiles remain.

Top navigation order: Money, Nav, VMS, Menu. Bottom action bars use compact
buttons with separate keyboard badges, consistent spacing and right-aligned
Return/Cancel controls. Crowded screens wrap actions into two rows.

Code entry supports Ctrl+V paste, Ctrl+C copy, Ctrl+X cut and Ctrl+A select
all, plus Paste/Copy/Select all buttons. Notes and feedback accept these
shortcuts too. Heat now has its own flight instrument with shield protection
and the 90% danger marker; VMS fuel is shown separately.

Proximity mines cost 75 credits and require mech level 4; maximum four.
Outfitting shows the local and required mech levels even for ammunition.

## Station hostility cooldown

Station hostility cools after 30 minutes away from the station (more than 10,000 metres, deep space, or another system). Remaining nearby resets the timer; further attacks restart it. Planet profiles show the remaining wait. Outstanding fines and police reserves do not reset.

## Station patrol zones

Lawful stations patrol 5,000 m around themselves: pirates do not attack inside that radius, and a pirate chasing you breaks off when you enter it. The cockpit shows PATROL ZONE while you are covered. Lawless and Wartorn stations offer no patrol, and a station that is hostile to you will not protect you.

## Emergency close

Escape always saves and closes the game immediately, from every screen, including text entry and hyperspace. **Backspace** goes back one screen everywhere (in a text field it deletes a character instead), as do the Back, Return and Cancel buttons. In-flight logout still preserves your position and unattended recovery rules.

## One launcher, online or offline

The opening screen uses the supplied Riftdogs splash artwork, fitted without cropping. Click Play now, or use arrows and Enter. Play now plays online, with progress saved on the Riftdogs server, when you've been let in and the server can be reached; shared flight and combat remain future work. Otherwise Play now opens a notice, **Online play not available**: play will be offline, and game progress will not count towards the online game. It says why (you're offline, you haven't been given access yet, or this version is too old) and offers **Play offline** and **Back**: offline play carries on your offline game (`riftdogs/save.json`), which is kept on this computer and never counts online. The first time, it starts from your last online pilot's copy on this computer if there is one, otherwise a fresh pilot. `OFFLINE GAME` shows while you play. Escape closes the opening screen without changing either save.

Connection settings let you edit the server address, private token **file path**, and trusted-LAN HTTP permission. Tab switches fields; Ctrl+V pastes; Enter saves. Settings live in `~/.config/riftdogs/connection.json` (or XDG_CONFIG_HOME). The token itself remains in its private file. A connection that can't reach the server opens the same notice, so you can go back and retry or play your offline game. `--offline` opens the notice directly for offline play; server CLI flags still prefill an online connection.

The installer includes the artwork as a compressed BMP so no new runtime image libraries are needed.
