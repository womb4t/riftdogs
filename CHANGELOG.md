# 0.20.7 — fixes from your reports

- **Surrender works.** Cleared to surrender, the police stand down and you can dock.
- **Pirates stay in the patrol zone** but hold fire. Leave it and they attack again.
- **Space in a report** no longer fires your lasers.
- **Fuel shows its range** in light years.
- **Reports send at once**, not at the next check-in.
- Server: no change needed.

# 0.20.6 — 5 opens comms anywhere

- **5 opens comms from any screen.** Docked: the full Comms page, and 5 again goes back. Flying: the cockpit's Comms page.
- Server: no change needed.

# 0.20.5 — clearer first trip

- **Herbert stays put.** Clicking the cargo he names no longer closes his instruction, and station news no longer pushes it off the message line.
- **Clearer words.** "Press 2 on your keyboard", which keys buy and sell, that W and S set a speed the ship keeps, and what the * on contraband means.
- Server: no change needed.

# 0.20.4 — messages pop up

- **Messages from Riftdogs pop up.** Before Play now, or in game when you next dock. Enter closes it; it stays in comms.
- Server: no change needed.

# 0.20.3 — fixes from your reports

- **Shoot mines.** A laser sets a mine off; the blast hits anything within 190 m, you included.
- **The cockpit ship shows the station's direction.** The station is the gold mark on top; flying away turns the ship round.
- **Writing a report doesn't stop your ship.** Flight goes on behind Ctrl+0.
- **The intro says what the VMS is:** Vessel Management System, key 2.
- Server: no change needed.

# 0.20.2 — a calmer alarm

- **Calmer alarm.** One soft chirp instead of a beep.
- **Alarm switch.** Alarm ON/OFF sits under the ship in the cockpit; A flips it in flight.
- Server: no change needed.

# 0.20.1 — less reading

- **Crates.** Cargo is counted in crates, not tonnes: a 32-crate hold, prices a crate. Same numbers as before.
- **Less to read.** Screens, the manual, Herbert, Varga and Ada say the same in fewer words.
- **Shorter emails.** One line and a few bullets.
- **Right keys.** Three hints named the wrong key; they now say Ctrl+0, 1 (Nav) and Ctrl+E.
- Server: update the server for the shorter emails. Older games keep working.

# 0.20.0 — Play now, Windows and Linux

- **Play now.** There's one button. It plays online when the STA has let you in; if online isn't available it says so ("Online play not available") and plays offline.
- **Your pilot number comes first.** The first time your game checks in with your email, the STA gives you your pilot number and says whether you've been let in. Play, online or offline, starts once you have that number.
- **The offline game is kept.** Offline play is saved on this computer and is still there next time, but it never counts towards the online game: it's never sent to the STA or brought online. The first offline game starts as a copy of this computer's online pilot, if it has one; after that the two never mix.
- **Windows.** One line in PowerShell installs Riftdogs on Windows 10 and 11, with nothing to install first. Open it from the Start menu.
- **Linux.** One line in a terminal installs Riftdogs on Ubuntu, Debian, Fedora, Arch, openSUSE, Omarchy and others. It adds the graphics libraries from your distribution, so it may ask for your password.
- **Less reading with Herbert.** Everything he says is one sentence, and his panel shows one line at a time: Next turns to the next.
- **Fixes.** The game finds SDL and its font on every Linux distribution it supports.
- Server: update the server first. Then raise the minimum game version to 0.20.0: older games have no pilot number.

# 0.19.1 — solid ships

- **Solid ships.** The new ships are properly solid now: you no longer see through a hull to the lines behind it, from any angle.
- **Mech level.** A world's yard grade is now its Mech level (M5 in the top bar).
- **Admin: removing people from the waiting list.** For anyone running a server: the dashboard's waiting list has a Remove button, one person at a time or all you tick.
- Server: update the server for the Remove button. Older games keep working.

# 0.19.0 — the Riftdogs fleet

- **New ships.** Every ship in flight is now a 3D model of the Riftdogs fleet. You fly the RD-1 Kestrel; police fly the RD-3 Harrier; traders fly the RD-2 Longreach, RD-4 Wayfarer, TR-47 Mastiff and the claw freighter; pirates fly whatever they can get their hands on. Ships face the way they fly, other pilots' noses point the right way (even reversing), and your cockpit shows your Kestrel from above.
- **The Autopilot** (was the docking computer) now flies you in from wherever hyperspace drops you and docks, and stays on through a jump. It switches off if you're attacked or touch the controls, and it never docks you into an arrest: if docking here means arrest, it holds and tells you (R to surrender, then D).
- **New names and numbers.** Equipment: Autonomous Guidance Missile (AGM), Extended Cargo Pods, Energy laser, External Collection System (ECS), Asteroid Energy Weapon, Autopilot, Shield generator, High Energy Combat Weapon; the standard laser is the Burst laser. Governments: Lawless, Wartorn, Autocratic, Collective, League, Self Determined State, Corporation. Tech level is now Yard grade.
- **Your kit.** Fuel is shown in litres (a 20,000 L tank, a little more range than before); the hold is four 8 t cargo pods (32 t), upgraded to four 10 t pods (40 t); you start with 2 AGMs and carry up to 6. Existing pilots keep everything and get the higher limits.
- **The Rift Era.** STA dates now count years of the Rift Era: today is 218 RE.
- **Skipper.** You're the Skipper now, everywhere.
- Server: update the server first. Older games keep working.

# 0.18.1 — Ada Morrow and the comms page

- **Chief Engineer Ada Morrow** now gives the word about the alpha test, with her own portrait, after Herbert's guided trip. Herbert sticks to flying and trading.
- **Docked, 5 opens the full comms page**, as Ctrl+5 does. Its Log tab now does what the old side panel did: type and send (Enter), set the priority (P), quick replies, and Call Herbert. 5 again takes you back.
- Server: no change needed.

# 0.18.0 — Founder Members

- **Founder Members.** Every pilot let in during the alpha is a Founder Member, and their Trade Dog Licence carries a red FOUNDER MEMBER stamp. It shows once your game has heard from the STA this session.
- Server: update the server first. Older games keep working, so the minimum game version stays where it is.

# 0.17.0 — names and the STA registry

- **Your pilot number is your identity.** New pilots choose a commander name once: on the join form, at sign-up, or on the name screen at first login.
- **The STA registry** (VMS, then N): rename while docked for 500 cr, once a week. Your first name is free.
- **Other pilots see your commander name and pilot number.** The Target page and comms contacts show the pilot number, current name and former names with STA dates. Ctrl+T reports a name.
- **The licence always shows your name.** The Name switch is gone.
- **Deleting your account is confirmed with your pilot number.**
- **The alpha test is obvious:** RIFTDOGS / ALPHA in the top bar, a line on the start screen, Ctrl+0 everywhere, Herbert says it once, and an ALPHA TEST REPORT screen.
- **Menu → Alarm sound On/Off**, kept per computer. Warnings still show.
- **Canisters and ore stay where they are** until you're 20 km away or leave the system. The scoop works on what's below the nose, otherwise it bounces off the hull: 2 s a tonne.
- **Names can't pass for Riftdogs or the ship's computer.** Riftdog in any disguise (Rift-D0g, The Riftdogs...), YOU, DSC, Herbert and the radio voices are refused.
- Server: update the server first, then raise its minimum game version to 0.17.0.

# 0.16.0 — first flight, smoother

- **Herbert calls every new pilot.** Leaving the opening pages with Back no longer leaves him waiting.
- **Shorter opening pages:** two lines each. Herbert teaches the keys.
- **You launch facing away from the station**, flying out of the port. Arriving from hyperspace you still face it.
- **Guidance first, clearance close in.** Herbert says Y for guidance, then R for clearance once inside 2.5 km on the Docking page, and reminds you as you cross it, so the 120 seconds don't run out on the way in.
- **Herbert's instruction stays up while you trade.** UP/DOWN, B and S work under his panel while he guides you.
- **Guidance can go offline.** Heavy damage (under 50% hull), a ship overdue its service, or a solar flare: GUIDANCE OFFLINE, and you fly her in by hand. Nothing on the ship goes wrong during Herbert's lessons.
- **The Docking page always gives your range to the system's station**, near or far, cruising too.

# 0.15.0 — the Trade Dog Licence

- **The Trade Dog Licence.** A licence from the Sovereign Trade Assembly (STA) says you can fly. Open it from VMS, then D.
- **A logbook of nine skills**: Trading, Jump flight, Non-jump flight, Combat, Mining and scooping, Views, Rescue, DSC and Comms. They're scored quietly as you play; the licence screen shows which you've shown.
- **Herbert's lessons.** Four short ones, asked for from the licence screen: combat, mining and scooping, DSC and rescue.
- **Examiner Varga's check flight.** Launch and take radio station control, fly to a marker beacon without the jump drive, answer a staged distress call on DSC, then dock against the clock.
- **The card and the QR code.** Online pilots are issued the licence under their ship number. The card shows a QR code that links to riftdogs.com/pilot/ and your number, and you can switch it between Public and Private.
- **Reputation stars** on the card.
- **Herbert retires once you're licensed.**
- Server: update the server before (or with) this release. An older server rejects saves from licensed pilots.

# 0.14.1 — playtest fixes

- **Your speed is in the forward view**, bottom left, where you're looking. It turns red and shows the limit (SPEED 40 / 25) when you're cleared to dock but going too fast.
- **Herbert tells you about Y guidance** as you near the station: R for clearance, then Y lines you up on the port and leads you in while you work the throttle.
- No stutter the first time you see a station: the stations' shapes are built when the game starts.

# 0.14.0 — the new cockpit

- **A new cockpit.** Target and ship panels, a radar with bearing and heat, gauges for speed, fuel, heat, shields and weapons, and a Controls button for mouse flight.
- **A middle screen with seven pages**: Docking, Target, Comms, Nav, Cargo, Market and Combat. `[` and `]` turn the pages. A page that needs you lights red, and `\` jumps to it. In flight 5 opens Comms there.
- **New stations.** Four station types in 3D, with far edges dimmer. A station has a port at each end; dock at either one, within 30 degrees of its axis. Autodock turns and lines up. Near the port a bright gold box shows the approach, and the STATION beacon and Y guidance lead to the nearer port. The docking slot is a solid black opening. Lasers hit the station's real shape. You can't see through objects any more: a station's near side hides its far side, and ships, asteroids and mines hide what is behind them.
- **A top bar with keys 1 to 9 on every screen.** The right-hand buttons are gone. Quit is the first item in 4 Menu, and modal screens have a Back button.
- **Y guidance lines you up on the port.** From outside the 30 degree cone it flies you out to the port's axis, then glides onto the axis as you close, so it can bring you into the slot. The canopy says GUIDANCE Y LINING UP meanwhile.
- The DAMAGE row leaves out whole fault names (shown as +N) instead of cutting one in half.
- **Start screen.** The queue line no longer runs into the buttons. On the Riftdogs server, Online play before you're let in tells you where you stand (your place in the queue, or that it can't reach the server yet) instead of opening a sign-up form, and you're not asked for your email a second time.
- From 4 Menu, another number opens its screen. The dead and prison screens have a Quit button again.
- Long ship messages wrap onto two lines. The manual's Keys page fits above the footer.
- **Herbert on screen.** He no longer just rings the radio: a panel with his portrait opens on the market screen while you're docked, and offers to show you the ropes. Tab or Left/Right picks a choice and Enter takes it; any other key closes the panel and does its usual job. Say yes and he talks you through your first trip; say no and he leaves you to it, and offers again if you call him docked. In flight his instructions sit in a small card in the forward view, or on the chart. He has five faces and talks like himself now, every line rewritten. Ctrl+H or 5 still calls him for your first three trips.

# 0.13.0 — Herbert

- **Herbert.** An old hauler calls brand-new commanders and talks them through their first trip: buy, launch, jump, dock, sell. He stays on the radio (5 comms panel, or Ctrl+H) for your first three trips. Existing commanders don't get the call.
- Herbert works offline.

# 0.12.0 — every copy stays in touch

- **Every copy checks in.** The first time you start, the game asks for your email. News and offers are sent only if you tick the box. It then checks in with Riftdogs whenever the computer is online, offline play included, sending that email, the install ID and key Riftdogs gave this computer, the game version and your platform. See PRIVACY.md.
- **Messages from Riftdogs** appear in the communicator (press 5) as RIFTDOGS. Important ones also say so on the cockpit message line.
- **Bug reports and suggestions** now go out the next time this computer is online, in offline play too.
- **Forget this computer** in Connection settings removes this install, its email and its messages from Riftdogs.
- The start screen shows your place in the queue, and has a Join the galaxy button.
- **Update notices.** When online play needs a newer version, the start screen says so first; if you chose Not now, U brings the update question back.

# 0.11.1 — Mac launch fix

- **Mac: the app opens again.** On Macs whose disk ignores capitals in file names (the default), the 0.11.0 installer wrote the launcher over the game's own copy of Python, so the app started itself in a loop and never opened. The launcher now has its own name. If Riftdogs 0.11.0 won't open on your Mac, install again from the release; your saved game is kept.

# 0.11.0 — the communicator

Every ship now has a number, and you can talk to other pilots.
- **Ship numbers.** Online, your ship gets a number like RD-4471. It is yours for good, and never reissued to anyone else.
- **Comms panel (5).** Press 5 to open a comms panel beside the cockpit while you keep flying; Enter types a line and Enter sends. Docked, it replaces the Commander Status panel while open.
- **Full comms page (Ctrl+5).** The log with filters, your contacts and requests, the Distress tab (DSC alerts, which you acknowledge to track), missions and info. Backspace returns.
- **Channel 16** reaches every pilot in your star system. **Direct messages** reach your contacts anywhere and wait for them if they are offline, up to 30 days.
- **Three ways to swap numbers:** docked together, hailing in flight, or typing a number in. Characters will introduce you in later releases.
- **Priorities:** Mayday, Pan-Pan, Sécurité and routine: P on the panel steps through them. Mayday and Pan-Pan carry your ship number and system. Calls also show on a strip above the news ticker.
- **Blocking and reports.** Blocking is silent. Report a message and the operator reads it. Rate limits keep it quiet: messages, contact requests and reports are limited per ship.
- **Solar flares** hold direct messages until the flare ends; channel 16 still works inside your system.
- Messages and contact requests are deleted after 30 days, and deleting your account deletes all of it. See PRIVACY.md.

# 0.10.2 — rail buttons fixed

- **Clicking the right-hand buttons in flight now opens the screen on the button.** Before, clicking 6 to 0 with the mouse while flying could do something else instead: 7 Cargo asked for docking clearance and 6 Ledger could send a distress call. The number keys always worked.

# 0.10.1 — trading pays

- **New name: Riftdogs.** Driftdogs is now Riftdogs, at riftdogs.com. Install it fresh with the commands in the README; the online galaxy and your commander carry on.

From your feedback: fuel and bad guesses were eating the profit.
- **Fuel costs about a third as much:** 2 to 5 cr a unit, so a full tank is at most 35 cr (it was up to 98).
- **New pilots start with 400 cr** (was 150), enough to fill most of the starter hold.
- **Cargo screen (7).** Docked or in flight: what's aboard, what you paid, what it fetches here, the best known sale within a full tank with profit a tonne, and the three best stops for the whole load with the fuel to reach each.
- **Know before you buy.** The market's BEST SALE column now shows profit a tonne, red when nobody in range pays more. Every purchase names the best known sale, or warns you when there isn't one.

# 0.10.0 — Driftdogs opens the doors

- **New name: Driftdogs, and a fresh start.** "Star Trader" was too close to other space trading games, so the game has a name of its own. The splash art, window title, menus, app launcher and Mac app all say Driftdogs. Everyone starts again: the online galaxy has been reset, and saves from earlier versions don't carry over. Online play is by invite: join the waiting list at driftdogsgame.com.
- **Payment codes** open soon, once the new checks have settled in. When they do: online and docked, Money (3) then R lets you pay another pilot with a code. Create a code for 10 to 50,000 credits (1% fee) and hand it over; they redeem it at any station. A code nobody redeems is refunded to you after 7 days, without the fee.
- **Ticker stories open a detail window.** Click a story in the Relay's ticker for the full picture behind the headline.
- **The Sovereign Trade Assembly.** The STA, the galaxy's parliament, now has a name in the introduction, the pilot handbook and its Acts.
- **Safer invites.** New invite codes hold a one-time claim, not your login, and expire after 7 days.
- **Your account, your choice.** Connection settings has Remove my email and Delete my account (type your commander name to confirm). The start screen links the privacy notice and the terms of play.
- **Signed updates.** The game installs only releases signed with the Driftdogs release key, and says so if one isn't.
- **Sealed offline saves.** Saves made offline are sealed, so a save edited by hand can't be imported into the online game.
- **Version check.** If your game is too old for the server, it says so plainly and points you to the update instead of failing quietly.
- **Smoother docking.** Docking no longer waits on the network.
- **Fixes.** The pilot handbook's key hints now match the keys (Nav is 1, VMS 2, Money 3).

# 0.9.6 — long-range scanner

From your suggestions:
- **Long-range scanner** (outfitting, 900 cr, tech 6). Ctrl+L or the RNG button on the radar switches between 2.5 km and 25 km. On long range, contacts sit at their true range instead of piling up on the rim, and ships in distress are found from much further away. With the DSC console fitted, the selected caller shows its identity and range on the radar ("235 104 377 6.5 km"); the radar's bottom line shows the range to whatever you have selected.

# 0.9.5 — the Relay ticker

New:
- **The Relay's news ticker** runs along the bottom of every screen, cockpit included: Council decrees, the STA Tally and galactic events. News travels over the subnet; during a solar flare only local news gets through. The window is 30 pixels taller to make room.
- **The splash screen holds for 4 seconds** before online play connects by itself. Any key still stops the countdown.

From your suggestions:
- **Classic steering.** LEFT / RIGHT now roll the ship and UP / DOWN pitch it: roll, then pull up to turn. Q / E are now the rudder for flat turns. Docking: roll with LEFT / RIGHT to match the slot.
- **Scooping shows your totals:** "Scooped 1 t of ore. 5 t aboard, hold 12/20 t."
- **Cargo canisters keep their secrets.** Cargo spilled from ships shows as CANISTER on radar; you find out what's inside when you scoop it. Rock fragments show ORE, GOLD or SILVER.
- **Shake a pirate off your tail.** Brake hard and a pirate behind you overshoots into your sights. Pirates on your tail also make firing passes every few seconds.

From your bug reports:
- **Pirates no longer lock onto your side or tail.** A pirate behind you was pulled back to the same spot every frame, so turning towards it could never bring it into the crosshairs. Once out of missiles, you could not win the fight. Turning now swings pirates round into view.

# 0.9.4 — scoops and rocks

From your bug reports:
- **Scooping takes time.** Scoops now draw in one piece at a time, 4 seconds a tonne, while you stay slow (50 or below) and within 260 m. The HUD shows progress; speeding up or flying off loses the piece being drawn in. O shows what the scoops are doing.
- **Rock fields don't refill on every launch.** The rocks near each station grow back one at a time, 30 minutes after being cut, so mining, docking and relaunching no longer refills the field.
- **A refused jump tells you what to do.** If you lack fuel to jump, the message says what interstellar cruise (T) would cost instead (slower but cheaper), or to refuel. Best-in-range prices assume a full tank, so a far destination may need cruise or a refuel.

# 0.9.3 — full statement

From your suggestions:
- **The trade log is now a full statement (Money, then T, or 6).** Besides market trades it lists every payment and receipt: kit bought and sold, fuel, service and repair parts, bays, engineering training, fines, bribes, salvage and recovery fees, credits lost with a ship, station jobs, assists, bounties, the Crymto exchange and bank transfers. Each line shows money in or out and your balance after it. Payments made partly in Crymto show a line for each currency. It keeps the last 200 entries.

# 0.9.2 — money reports

From your suggestions:
- **Money / Reports (Money, then E).** Shows where your money came from and went (trading, bounties, jobs, running costs, fines, rescue fees and lost ships) for today, the last 7 days or all time. It also shows your earnings per hour and per trip next to the average commander, with a few lines on what is costing you most. Averages appear once 3 commanders have played in the period; the server only ever sends averages, never another commander's figures. Records start with this version.
- **The trade log has In, Out and Balance columns**, and totals money in and out at the top.
- **Sell your ship's kit.** In Outfitting, S sells the selected item back for half its new price: lasers, mounts, scoops, the cargo bay (once the hold is down to 20 t), docking computer, missiles and mines. Selling a laser puts the built-in pulse laser back on that mount. Buying a laser now tells you the pulse laser is kept: V switches lasers, and a rear laser mount carries one behind you.

- **Screen buttons down the right-hand side** for 5 Comms, 6 Trades, 8 Engineering, 9 Manual and 0 Home, so the screens past 1–4 are easy to find. The window is a little wider to make room.
- **Newcomer Charter.** Until Operator rank, legal sales at Halvora, Meridel and Brennix (low-tech, well-policed worlds) pay half your profit again, up to 40 cr a tonne, and Charter patrols turn many pirates away there. The Charter ends at Operator, pointing you to the core worlds.
- **Settle with the police by radio.** If flying too close to a station was your only offence and you have not fired on the police, R now pays your fines on the spot: the police stand down and you are cleared to dock. Without the money you surrender as before. The warning before police launch is now 20 seconds instead of 12.
- **Prices hold steadier between stops.** Deliveries by other traders and station production now reach prices over about half an hour, so a margin you saw at one station is mostly still there after a stop on the way. Your own trades still move prices at once.
- **Crymto goes further.** Anarchy and feudal ports take Crymto for anything (market goods, kit, fuel, service, bays, training and fines), spending it before credits. Every station now has a Crymto exchange: cashing Crymto costs 20% at lawless ports, 30% under dictatorships, communists and confederacies, and 40% in democracies and corporate states. Lawful ports also run compliance checks, more often where the Council funds more police: a check freezes half the Crymto you tried to exchange and adds a 10% fine. Buying Crymto costs 10% everywhere.

From your bug reports:
- **No more same-dock contraband profit.** Contraband could be bought and sold back in the same dock at a profit, because the smugglers' premium only applied to selling. The street price now carries the premium too, so buying always costs more than the same dock pays, and only a cargo run makes money.
- **B spends Crymto on contraband.** Contraband is paid for in Crymto first everywhere, then credits, without needing C.
- **Engineering training works when docked.** Opening engineering with 8 from the trade log, Money or another screen said training was only available while docked, even when you were.
- **Selling scooped or salvaged cargo no longer shows a false loss.** Cargo lost when your ship is destroyed, seized by customs, taken as a rescue fee or moved to a station bay used to leave its purchase cost behind, and the next free tonne of that good was charged for it. The cost now goes with the cargo (station bays keep it until you take the cargo back), and saves are cleaned up when loaded.
# 0.9.1 — fix: the game closed as soon as it went online

- **0.9.0 closed a few seconds after starting** for anyone playing online: the installer did not copy two new files that came with the living economy, and the game crashed when the first market update arrived. Updating installs them. If the game closes before you can accept the update, run `python3 ~/.local/share/star-trader/update.py` in a terminal.

# 0.9.0 — the living economy

The galaxy's economy now behaves like a real one, and it has a government.
- **Worlds change what they make.** Industries grow where their goods are scarce and dear and shrink in a glut, so a world that can't earn a living turns to something else. Prices come from what each world actually makes and uses, and populations grow with the traffic they get, so the galaxy gets busier as more commanders join.
- **Needs come in order.** People buy food and medicine first, then weapons for self-defence, clothes and their habits, then computers and machinery, and only then gold, silver and other luxuries. A poor world, or one where food is dear, cuts luxuries first.
- **The Galactic Council governs.** Every 6 hours it reviews every world. It sets a **trade tax** on every purchase and sale (shown in each exchange's header; lawless worlds pay none, struggling worlds pay less) and a galactic **interest rate** that steers spending and building. It funds station upkeep and police, licenses new industries, sends relief convoys, pays development grants to the weakest worlds, and builds **hyperspace beacons**: jumps to and from a beaconed world take 10% less fuel, shown on the Nav map.
- **Contraband follows demand and risk.** Smugglers don't avoid policed worlds; worlds pay them for the risk of bringing contraband in. Where customs and pirates take more cargo, contraband sells for more. Customs search harder where the Council funds more police, and less where it doesn't.
- **The news, from The Relay** ("News at the speed of the next jump"). The start screen carries the Council's latest decree, the main point of *The STA Tally* (the economy's daily figures from the Galactic Assay Office) and the latest Act of the STA, starting with *The Living Economy Act*. In game, new decrees and each day's Tally appear as news; a solar flare holds news from other worlds.

# 0.8.13 — steady prices, attack alarm and scoop fixes

From your requests:
- **Prices hold for the whole deal.** Pressing B (or S) again and again on the same cargo keeps the price you started at. The deal ends when you pick other cargo, switch between buying and selling, stop for 10 seconds or leave the station; then the price catches up with the market. Your own trades only ever move prices against you during a visit, so buying a load and selling it straight back can't make money.
- **Attack alarm.** A flashing red ALARM bar and a beep when a hostile ship or police are on you, you're under fire or taking damage, a mine is ahead, you're about to hit a rock, or you're overheating. X silences it until that danger is over; a new danger sounds again.
- **Scooping is announced** as a ship announcement, and the cockpit shows the nearest ore and what the scoops need: SLOW BELOW 50, CLOSE TO 260 m, HOLD FULL or COLLECTING.
- **The text cursor is a flashing solid block**, like an old terminal.

From your bug reports:
- **Y turns approach guidance on and off again** (0.8.10 had moved it to Ctrl+G only; Ctrl+G still works).
- **"Write a description first." no longer follows you back to the cockpit.** It now shows on the bug report screen only.
- The cockpit shows fine steering as ^F (it said I, its old key).

# 0.8.12 — screens numbered left to right

From your suggestions:
- **The top bar now runs 1 Nav, 2 VMS, 3 Money, 4 Menu, left to right, with each number on its button.** The number row matches: 0 home (the market when docked, the cockpit when flying), 1 Nav, 2 VMS, 3 Money, 4 Menu, 5 Comms, 6 trade log, 8 engineering, 9 help. Press the same number again to go back.
- **Bug reports and suggestions moved to Ctrl+0**, from anywhere. Menu (4), Report a bug still works.
- **Text boxes show a blinking cursor:** bug reports, notes, commander name and credit codes.
- Breakdown messages now point to Ctrl+E for a distress call (the old key was 6).

# 0.8.11 — fix: Flight controls button overlap

From your bug report:
- **The Flight controls button in the cockpit no longer overlaps the text beside it.** 0.8.10 gave it a stray "C" key hint (it has no key), which made it wider. Buttons without a key no longer show a hint anywhere.
- **The docking readout says "R radio"**, the new key for request docking, not "7 radio".

# 0.8.10 — new keyboard layout: numbers for screens, letters for actions

From your suggestion: every control now has a keyboard shortcut, laid out so it is easy to remember.
- **The number row opens screens, from anywhere:** 1 home (the market when docked, the cockpit when flying), 2 Nav, 3 VMS, 4 Money, 5 Comms (DSC console), 6 trade log, 8 engineering, 9 help, 0 feedback. Press the same number again to go back. Numbers never do anything else.
- **Letters are actions on the screen you're on, named for what they do.** In flight: D docking computer, R request docking, F look behind, L lay a mine, J jammer, Tab next target (K cloak, M missile, V laser, H jump, T cruise, O scoop and N hail are unchanged). In Money: B bank, X exchange, R redeem a code, F pay fines, J jobs, T trade log. Hails and job questions are answered with A, B, C (and Y to accept, P for payment in cargo).
- **Rarer flight controls use Ctrl:** Ctrl+S/P/R/U select the station, planet, rocks or sun beacon, Ctrl+F fine steering, Ctrl+G approach guidance, Ctrl+E distress call. Anywhere: Ctrl+N quick note, Ctrl+M full screen (no function keys needed).
- **Buttons show the new keys**, and the handbook (9) opens on a new Keys page listing what moved: Nav was G, VMS was X, Money was 9, Help was 1, docking computer was C, request docking was 7.

From your bug report:
- **The market notes no longer run under the Commander Status panel.** The solar-flare message was too long for the space; it's shorter now, and so is the outfitting hint.

# 0.8.9 — the economy breathes

Stations now have living economies, shared by every commander on the server.
- **People consume, workers produce.** Every planet's population needs basics (food, medicine), then comforts (textiles, computers, machinery) and, when they are doing well, luxuries (gold, silver, narcotics, arms). Factories turn out goods by economy: agricultural worlds make food, textiles and narcotics and need machinery; industrial worlds make machinery, computers, medicine and arms and need ore and food; frontier mining worlds make ore, gold and silver and need machinery and food.
- **Prosperity matters.** A well-supplied world becomes Thriving: its workers produce more and it buys more luxuries. Starve it and it slides to Struggling or Destitute and its factories slow. Populations slowly grow or shrink with prosperity.
- **Busy stations move faster.** The more ships trade at a station (commanders and bot freighters), the faster it consumes and produces, so the economy keeps up as more pilots join.
- **Gluts clear and shortages bite.** Dumped goods are slowly used up instead of staying cheap forever, and a world that makes nothing of something keeps needing it.
- **Galactic news.** Famines, plague outbreaks, mining booms, factory strikes, bumper harvests, festivals and local wars hit stations for 1–2½ hours and push prices hard. Every commander sees the same events. A solar flare blocks news from other systems.
- **See it in the market.** The stock column turns orange where a good is wanted and blue where there is a surplus, and a line under the market shows the population, how they are doing and how many ships are trading (or the running event). Planet profiles show what a world makes, its prosperity, what it wants and what it has spare.
- **Trading pays again.** Bot freighters used to haul any gap above 8%, so prices ended up nearly the same everywhere. They now only haul gaps of 60% or more, leaving the good routes to commanders.
- Routine trader and news messages no longer push an urgent warning off the screen.

Under the hood, each station is brought up to date in one step when someone looks at it, rather than ticking every station all the time. That is what an unlimited galaxy will need.

Server: update the server before (or with) this release. Older games still work with it; they just don't see the economy news.

# 0.8.8 — answer the update question first

- **The game waits for your answer when an update is out.** The start screen used to show the update offer as one line under the buttons, so you could click Online play and start without seeing it. Now the update question replaces the buttons: Update now (Enter or U) or Not now (N or Esc). Online play, Offline play and settings only appear once you have answered, and the game no longer auto-connects past it. Not now plays your current version and asks again next launch.
- `--offline` launches ask the same question in a window before the game opens, instead of only showing a desktop notification.

# 0.8.7 — a living galaxy: shared markets, traders, DSC distress calls and solar flares

From your bug reports:
- **BEST IN RANGE fills in when you arrive.** It used to list only systems the fuel left in your tank could reach, so straight after a jump every row showed "-". It now shows the best sale price within a full tank's reach, since you can refuel before leaving.
- **Every rock breaks, whatever laser you use.** Silver (and gold) rocks only broke with the mining laser selected. Now any laser cracks any rock; what's left to scoop depends on how gently it cuts: the mining laser leaves 3 pieces, pulse and beam 2, and the military laser smashes rocks fastest but vaporises most of the ore (0 or 1 piece).
- **Destroyed ships spill cargo.** Pirates drop plundered goods and police ships drop seized contraband, as well as disabled ships and traders. Fly slowly with scoops to collect it.
- **Disabled ships are no longer on every flight.** About one flight in three, a ship somewhere in the system (3.5–8 km away) calls for help a few minutes after you launch.
- **Fuel scoops checked.** They work: skim below 280 m altitude at speed 10–60 to refuel. The sun beacon hint now gives the same figure as the cockpit readout.

New:
- **One shared market.** Station stock is now held on the server, so every commander buys from and sells to the same stations; if another pilot empties a station of computers, you'll find it empty too. Offline, the game carries on from the last stock it saw.
- **Supply and demand.** Prices follow stock: scarce goods cost up to 1.5x, gluts sell down to 0.75x. Stations slowly produce goods back to their normal level.
- **Bot traders.** Freighters buy goods where they are cheap and ship them to where they are dear, so stock moves around the galaxy. You will see them launch from the station and jump out, or jump in and fly to dock (white freighters on the scanner; 5 targets them). While docked, the market tells you when one arrives or leaves. Their cargo only reaches the other station if they make it: shoot one down and its cargo spills for you to scoop (100 cr fine in lawful systems).
- **DSC comms console** (450 cr, tech 3). Like a marine DSC radio, it receives distress alerts carrying the caller's identity, nature of distress (fire, hull breach, life support failure, drive failure) and position. Alerts repeat every minute until acknowledged. TAB opens the console; ENTER acknowledges and locks your direction marker on the vessel. Fire and hull breach crews don't last long: reach them in time or the alert stops with the vessel lost.
- **Any laser on the rear mount.** The rear pulse laser is now a rear laser mount (still comes with a pulse laser). In rear view (4), V moves any laser you own onto it; each bought laser sits on one mount at a time.
- **Solar flares.** Every so often (about once every two hours) a flare blacks out deep-space comms for 4–10 minutes: BEST IN RANGE turns to static, planet profiles show no prices for other systems, and the nav map stops showing other commanders. Local trading, docking, hailing, DSC and distress calls still work. Every commander sees the same flare at the same time.

Server: update the server before (or with) this release; it now holds the shared market (`PUT /v1/market`).

# 0.8.6 — the newest save wins

- **No more "Local and server saves differ".** When the copy on your computer and the copy on the server have both changed, the game now keeps whichever was played most recently and uploads or loads it automatically. The other copy is kept as a backup beside your save (`save.server-copy-…` or `save.before-restore-…`).
- **A dropped connection no longer stops syncing.** If the server saved your progress but the reply was lost, the game used to treat its next upload as a conflict and stop syncing for the rest of the session. It now picks up the server's revision and carries on.

# 0.8.5 — updates ask first

- **Updates ask first.** The game no longer installs a new release by itself. When one is out, the start screen says "Update vX.Y.Z is available · Enter: update now · Esc: play vCURRENT". Enter (or a click on that line) installs it, shows "Installing update… your saved game is kept" and restarts into the new version; Esc plays the current version and the game asks again next launch. A failed update is reported on the start screen and the current version stays playable (details in update.log). Works the same on Linux and macOS. With --offline, the game only notifies you that an update is available.

# 0.8.4 — fuel and course bearing fixes

From your bug reports:

- **Normal flight burns a quarter of the fuel it did.** Flying out past a station's 5,000 m mass lock and in from a hyperspace arrival used to cost about 1.4 units per trip; it now costs about 0.4. The launch check reserves enough for that flight as well as the jump, so it no longer passes you and then leaves you short.
- **You can fly toward a galaxy course.** The course arrow and target bearing now stay fixed in space, so turning toward them brings the course ahead. Before, the bearing turned with the ship and could never be reached.

# 0.8.3 — new community server

- The game now connects to the new community server at https://141-147-67-78.sslip.io. Paste your new invite code in Connection settings to join it.
- Accepting an invite starts a new commander on that server; it no longer copies in an offline pilot.

# 0.8.2 — clearer damage wording

- A damaged laser now shows LASER MALFUNCTIONING (and "LASER MALFUNCTION" when a shot misfires), so it is not confused with the signal jammer.

# 0.8.1 — disabled ships allow for stray fire

- Like stations, a disabled ship treats its first three hits as stray fire from a nearby fight: the crew radios "Cease fire!" with a count of hits left. A fourth hit within five minutes and they fire back. Quiet for five minutes and the count resets. They will still negotiate after stray hits.

# 0.8.0 — salvage, negotiation and battle damage

- **Hail disabled ships (N).** Offer to restart a stranded ship's drive with one unit of your fuel and name your price: 50, 120 or 250 cr. The crew accepts what they can afford (more when their hull is failing), counters with their limit, and stops talking if you push too hard. They can pay in cargo instead.
- **Or take it by force.** A destroyed disabled ship spills 2–4 cargo canisters your scoops collect, but a lawful station fines you for attacking a helpless vessel.
- **Disabled ships fight back.** Fire on one and its crew swings what thrust it has left to return fire; the more damaged it is, the worse it aims.
- **Battle damage.** Your ship turns more slowly as the hull weakens (down to 40% at zero), and damaged systems fail intermittently: scanner faults below 60% hull, target bearing offline below 45%, laser jams below 30%. Station repairs fix everything.

# 0.7.1 — name your commander on the welcome screen

- New pilots type their commander name on the first welcome page, with a reminder that it can be changed any time under Menu, Commander name.

# 0.7.0 — your bug reports and suggestions

Everything here came from in-game reports.

- **Visible combat.** Ships, asteroids and missiles explode on screen. Missiles fly to their target. The cockpit shows the target's shield and hull.
- **Disabled ships can be destroyed** with lasers (a 100 cr fine at lawful stations for attacking a helpless vessel).
- **Mining feedback.** Each mining-laser hit reports progress; other lasers explain that only a mining laser breaks rock.
- **Gold and silver.** New commodities, scarce at stations, and found in rare GOLD ROCK and SILVER ROCK asteroids that take more cutting. Scoops collect the metal automatically.
- **A real fuel market.** Fuel costs 7–14 cr per unit depending on the system, and stations buy it back (VMS, K). Skim a sun for free fuel and sell it. A short wallet still buys whatever whole units it can.
- **Station mass lock.** Hyperspace needs 5,000 m clearance from a station, and jumps now arrive outside the patrol zone, where pirates can be waiting.
- **Best sale in range.** The market shows the top sale price for each commodity at systems your fuel can reach.

Older saves gain the new commodity slots automatically, and the server accepts saves from both older and newer versions.

# 0.6.4 — trade log and sun-skimming readout

- **Trade log** in Money (6): your last 60 trades with time, station, price and the profit on each sale. Viewable anywhere, docked or in flight.
- **Sun skimming readout:** near the sun the heat panel shows your altitude above the surface and whether your fuel scoops are collecting, or why not.
- **Automatic ore pickup:** fitted scoops collect ore fragments when you fly slowly within 260 m.

# 0.6.3 — game introduction

- New pilots get a four-page introduction: who you are, the point of the game, how to play, and how to send bug reports and suggestions. Reopen it any time from Menu, Introduction.

# 0.6.2 — fallback server addresses

- Online play tries each address in `fallback_servers` (Connection settings file) when the main server address does not answer, so a host's home-network name keeps working when the public link is down.

# 0.6.1 — online settings that work from anywhere

- New installs point at the community server's public address, so online play works away from the host's home network.
- The new-pilot screen has a Paste invite button (Ctrl+V works too), so players with an invite code are set up in one click.

# 0.6.0 — Mac install with nothing else needed

- **One-line Mac install on a brand-new Mac.** No Xcode tools, git, Homebrew or Python needed:
  `curl -fsSL https://raw.githubusercontent.com/womb4t/driftdogs/main/install-mac.sh | bash`
  The app carries its own Python 3.12 (Intel or Apple Silicon), SDL2 and SDL2_ttf, and the Mac's trusted certificates for online play. It opens from Launchpad with its own Dock name and icon.
- **Updates no longer need git.** Installs that did not come from a Git checkout update from the release download.
- Tested on a stock-configured Intel Mac (no system Python or git on PATH): installs, launches, loads SDL from inside the app, connects over HTTPS, nothing quarantined.

Already have Star Trader on a Mac? Run the one-liner above once to switch to the self-contained app; saves are kept.

# 0.5.1 — Mac launch fix for Apple's Python

- Fix the Mac app crashing at launch when the installer used Apple's Command Line Tools Python (common on new Macs): its library link is now repointed after copying, and the installer checks that the bundled interpreter really starts, falling back to launching Python directly if not.

If Star Trader would not open on your Mac, run this once in Terminal:

```bash
cd "$HOME/star-trader" && git pull --ff-only && bash install-mac.sh
```

# 0.5.0 — shared universe preview, Mac support, law and order

- **See other pilots online.** Players on the same server see each other's ships, names and radar contacts in every system. This is an early preview: no combat, trading or collisions between players yet, and positions are reported by each game, not checked by the server.
- **Sign up in the game.** New pilots choose a name (and may give an email for game news) right from the Online play screen. Hosts can also send one-paste invite codes. Fresh installs point at the community server, and returning online players reconnect automatically.
- **macOS installer.** `install-mac.sh` sets up the official SDL frameworks and adds Star Trader to Applications with its own icon. Intel and Apple Silicon, no Homebrew needed.
- **Automatic updates.** New releases install themselves when the game starts. Saves are preserved.
- **Commander status.** Your name, rank (Newbie to Legend, earned from kills, trading profit and hyperspace jumps) and a 0–5 wanted level on the station screen.
- **Law and order.** A few stray shots at a station bring a call from station control and a fine instead of police. Lawful stations hold your launch until fines are paid. Wanted pilots can surrender and dock to be arrested; destroying police earns prison time (one real hour per day, up to seven), with daily work shifts or a 1-in-10 bribe to escape.
- **Patrol zones.** Pirates do not attack within 5,000 m of a lawful station.
- **Bug reports and suggestions** are logged in the game and sent to the developers when you are online. GitHub drafts are gone.
- **Quality of life.** Backspace is Back on every screen. Bank presets of 50/100/1000 cr plus a custom amount. Blinking cursor in Connection settings.
- **New star system names** (Halvora, Corvant, Meridel, Brennix, Skarrow, Velmora, Duskholt, Ambrell). Saves migrate automatically.
- **Fixes.** Python 3.9–3.11 compatibility, online saves survive a server address change, and the commander name shows when playing online.

# 0.2.26 — clear mine and missile availability

- Stop ammunition counts hiding technology restrictions in the outfitter.
- Show selected equipment requirements and local technology, with a visible failure announcement.
- Mines remain 75 credits at tech 4+, maximum four aboard.

# 0.2.25 — clipboard code entry and separate heat instrument

- Add Ctrl+V/C/X/A clipboard editing for codes, Notes and feedback.
- Add Paste, Copy and Select all buttons to code redemption, with visible selection.
- Separate heat from fuel: dedicated cockpit thermal gauge, shield readout and danger marker.
- Exercise native SDL clipboard access, Ctrl+V event routing and code redemption at four window sizes.

# 0.2.24 — Nav order and cleaner bottom action bars

- Rename the top navigation item to Nav and place it before VMS.
- Replace oversized footer buttons with compact, consistently spaced actions and separate shortcut badges.
- Align Return/Cancel actions to the right and wrap crowded toolbars safely.
- Preserve cockpit course information alongside the flight control button.

# 0.2.23 — top-level Money, VMS and Navigation

- Put Money, VMS, Navigation and Menu in the consistent top navigation bar.
- Add Vessel Management System for status, equipment, fuel, servicing, outfitting, engineering and launch.
- Remove scattered ship-service controls from trading; retain keyboard shortcuts.
- Rename G to Navigation and keep map/search/profile features.
- Preserve in-flight context when browsing hubs and prevent station services being used remotely.

# 0.2.22 — station jobs inside Money

- Remove duplicate Money buttons from station screens.
- Put Station jobs inside Money, with key 5 or J and a clear return to Money.

# 0.2.21 — repair installed updater checkout detection

- Verify a real Git checkout rather than trusting the existence of a .git path.
- Ignore empty placeholders in the installed game folder and follow install-info.json to the source checkout.
- Report a missing recorded checkout clearly while retaining origin/branch/local-edit safeguards.

# 0.2.20 — clearer controls and navigation

- Simplify the header to consistent Controls, Notes, Menu and Back/Save-quit actions.
- Group utility actions in a keyboard/mouse menu with focus highlighting.
- Keep Flight/Nav/Combat/Safety mouse controls in a separate collapsible flight panel.
- Use 32px click targets, updated handbook cards, visible toggle states and cleaner cockpit footer spacing.
- Global utility buttons no longer accidentally trigger job answers or Money actions.

# 0.2.19 — departure access checks and finite station defences

- Warn before launch about refused destination docking, hostile station guns, deep-space destinations and fuel reserves.
- Limit each station to six police ships, with persistent reserves and defeat counts.
- Defeating all six permits docking; station lasers warn for 15 seconds before firing within 2500m.
- Solar shields slow heat buildup but drain above 70% heat; failed shielding exposes the hull. Disable solar-zone shield regeneration.
- Add Money for banking/storage, exchanges, fine payments and one-time code redemption (STAR-TEST-100K grants 100,000 testing credits).
- Add a saved personal Notes notepad with mouse/keyboard scrolling.
- Keep an explicit locked, backed-up offline testing credit-grant command for administration.

# 0.2.18 — unambiguous stocktake answers

- Shortfall and surplus choices always use positive quantities, including when the manifest matches.
- Matching counts now have only one correct option: Matches manifest.

# 0.2.17 — feedback, Crymto and illicit payment deals

- Add Feedback 0: write bugs/suggestions, save offline drafts and open prefilled GitHub issues for manual review/submission.
- Contraband sales normally pay Crymto, a saved account balance retained after destruction and exempt from salvage.
- B buys with credits; C optionally spends Crymto on contraband, then credits for any shortfall.
- N offers an explicit one-tonne clean-credit settlement at a 15% discount.
- Feudal/anarchy exchanges offer disclosed 20% Crymto-to-credit and 10% reverse fees with net previews.
- Increase contraband demand prices so profitable routes remain worthwhile after conversion fees.
- Test report drafts/browser failures, text input, currency payouts, exchange restrictions/fees and death persistence.

# 0.2.16 — detailed planet profiles and economy header

- G then I, or Planet profile, opens a full planet information screen with mouse/keyboard browsing.
- Show demographics, coordinates, economy, government, technology, customs, docking eligibility, facilities and market quotes.
- Keep the map summary compact so information no longer runs off-screen.
- Show the current system economy and technology beside its name in the header.
- Record private planet messages and wanted/for-sale noticeboards as future features.

# 0.2.15 — planet-dependent smuggling margins

- Improve contraband route profits with distinct narcotics and arms supply/demand factors.
- Industrial sources are cheaper; agricultural narcotics demand and frontier arms demand pay more.
- Anarchy/feudal arms premiums and a modest corporate narcotics premium reflect government type.
- Keep dealer buy/sell spreads, customs enforcement and legal-goods pricing unchanged.

# 0.2.14 — daily station jobs and varied questions

- Each station offers 2-3 cargo shifts, 1-2 inventory shifts and one workshop shift per 24-hour cycle.
- Show remaining availability, daily job titles and refresh countdown; persist reservations across reloads.
- Refresh uses real elapsed time, including offline time, without accumulating missed-day shifts.
- Expand workshop to 30 questions, draw five per shift and shuffle answer positions for all job types.
- Vary cargo categories and inventory discrepancies, including matching manifests.
- Preserve active shifts across refreshes and upgrades.

# 0.2.13 — accurate laser hits and visible incoming fire

- Replace the oversized station aim area with hit detection against the drawn hull outlines.
- Resolve the nearest hull first; pirate hits do not also strike a station behind them.
- Asteroids and disabled ships block shots; mining still requires the mining laser.
- Incoming pirate and police attacks show coloured laser beams, muzzle flashes and rearward direction warnings.
- Regression coverage includes near misses, occlusion, pirate kills in front of stations and timed enemy beams.

# 0.2.12 — fix mouse clicks in scaled windows

- Remove the second mouse-coordinate conversion: SDL already scales events to the game resolution.
- Restore aligned button, map and scanner hit detection in resized/scaled windows.
- Add a real SDL event regression covering four window sizes, letterboxing, jobs, answers and held controls.

# 0.2.11 — visible station job selection

- Add a prominent top Jobs J button at the market, outfitter and bank.
- Allow J from the bank, and highlight clickable job cards.
- Add Up/Down and Enter job selection alongside mouse and 1/2/3 shortcuts.

# 0.2.10 — dockside jobs for stranded pilots

- J opens repeatable paid cargo-handling, inventory and workshop shifts while docked.
- No fuel, equipment or upfront credits required; five tasks and a 60/75/90-second shift.
- Guaranteed base pay; correct answers increase bonuses to 25/35/40 credits.
- Workshop XP grants a small capped repair-chance bonus without unlocking engineering levels.
- Saved shifts pause outside the jobs screen; completed payouts cannot be claimed twice.
- Mouse controls, station buttons and handbook instructions included.

# 0.2.9 — connected steering and flight instruments

- Arrows turn heading rather than strafing; stars and local objects rotate together, preserving range.
- Y approach guidance turns toward the target while leaving throttle and roll manual.
- Radar uses the cockpit coordinate frame, including roll and rear view, with ahead/behind labels.
- Target bearing instrument displays horizontal/vertical direction and explicit TURN cues.
- Fine controls and cargo mass continue to reduce turn rates.

# 0.2.8 — station warnings and police defence

- Uncleared docking approaches receive immediate and six-second warnings, escalating at 12 seconds.
- Stop outside the entrance, withdraw or obtain clearance to avoid escalation.
- Station laser hits immediately cause hostility, revoke clearance and trigger attacking police.
- Hostility and a one-time 150cr offence fine persist in saves; hostile stations refuse docking.
- Station defence reuses the active combat contact and queues dispatch if another enemy is present.

# 0.2.7 — more forgiving docking

- Add five degrees of roll allowance each side: docking now accepts +/-14 degrees.
- Gentle station contact at docking speeds causes minor damage; fast impacts remain dangerous.
- Keep slot alignment visible after docking clearance; improve collision recovery guidance.

# 0.2.6 — approach guidance and fine docking controls

- Y toggles local target centring, with manual throttle and station-slot roll; arrows cancel.
- I toggles 20% steering and roll sensitivity for precise docking adjustments.
- Mouse toggles, cockpit indicators, handbook instructions and saved assist settings.
- Galactic courses still require H/T; guidance disengages for unavailable or rearward targets.

# 0.2.5 — collisions, persistent risk, bank and storage

- Swept ship collisions, mutual damage/bounce and visible flashing announcements.
- Live two-second autosaves, exact clean-exit snapshots, persisted death and single-instance save protection.
- Offline unattended catch-up (up to 40 minutes); prolonged undocked absence triggers emergency salvage rather than a free station rollback.
- Bank deposits, local rented/owned cargo bays, protected stored assets and an explicit starter-ship recovery after destruction.
- Pilot handbook rebuilt as clickable tabbed cards; cockpit Actions grouped into Fly/Nav/Fight/Safety.
- Future plans recorded for uncaptained multiplayer ships, owned storage centres, tenant rentals, off-plan station funding, armed bases and fleets.

# 0.2.4 — gentler starter-ship maintenance

- Halve departure wear and routine servicing rates; hull repairs cost 30% less.
- A healthy ship gets four departures after service before neglect can cause a breakdown.
- Lower flight-count/wear contributions to breakdown probability; badly damaged ships still carry risk.
- Service quotes and actual charges use the same calculation. Existing saves receive the new pricing without conversion.

# 0.2.3 — recovery, engineering, station traffic and mouse controls

- Low/empty-fuel and destination-fuel warning before departure, including local approach reserve.
- Station departure requests and time-limited docking clearance; regulated ports can refuse wanted pilots.
- Distress calls: fixed 25% cash/cargo salvage within 5,000m of accepting stations, negotiated robot offers elsewhere.
- Explicit fee review, single settlement, equipment preservation and rescue even with zero cash/cargo.
- Maintenance wear and successive-flight breakdown risk; station service resets wear and flight count.
- Purchased engineering skill, probabilistic own-ship/disabled-ship repairs, crew rewards and commander-specific persistent failure cooldowns (30, 60, 120... real minutes).
- Clickable trade/equipment/map/scanner/offer selection, screen actions and a held-input cockpit panel for mouse flight, weapons and hyperspace.
- Original save migration, regression checks and rendered screen verification.

# 0.2.2 — cockpit navigation and hyperspace

- Gold navigation dots/brackets and edge arrows track the active destination in front/rear view.
- Top-down scanner shows ships, planets, stations and mines. Click a ship or press 5 to select it; a pink marker tracks its bearing.
- Hold H continuously for a three-second countdown. Releasing H or leaving the cockpit cancels before ignition; jump fuel is spent only at ignition.
- Animated star-stream transit, followed by a five-second arrival banner naming the destination and coordinates.
- Map-to-cockpit charging, fuel revalidation and destination snapshots keep the transition consistent.

# 0.2.1 — laptop controls and rear weapons

- Number-row controls: 1 manual, 2 updates, 3 fullscreen, 4 front/rear view.
- Rear view projects ships, mines and other objects behind the ship.
- Purchasable rear pulse laser (600 credits, tech level 4). Space fires only the weapon fitted for the current view.
- Front weapon selection, ship motion and original saves are preserved.
- Updated in-game help, HUD and documentation.

# 0.2.0 — navigation and ship systems

- Rotating-slot manual docking, collision damage and purchasable docking computer.
- Separate market buy/sell quotes, saved stock, expanded cargo hold and illegal goods.
- Outfitting with technology requirements: beam/military/mining lasers, limited missiles/mines, scoops, energy unit, jammer and cloak.
- Asteroid mining and collectible ore; sun skimming with fuel scoops and overheating.
- Searchable planet profiles, coordinates, arbitrary waypoint locks and navigation display.
- Slow, economical interstellar cruise versus immediate, expensive hyperspace; local fuel consumption and low-fuel warning.
- Cargo affects acceleration, braking, turning, top speed, fuel use and cruise ETA.
- Differing planetary sizes and local flight effects.
- Proximity mines for player/robot ships, stealth/jamming costs, customs, fines and basic robot police encounters.
- Version display, optional daily release notices and a user-run updater that stops on local changes.
- Original save migration, gameplay regression checks and Omarchy launcher verification.
- Separate next-expansion and self-hosted multiplayer roadmaps; the game remains single-player.

Upgrade from the first release: from your checkout, run `git pull --ff-only` then `bash install.sh`. Future updates can use `python3 update.py`. Quit before updating; saves are preserved.
