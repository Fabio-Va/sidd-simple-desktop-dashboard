# SiDD · sidd-simple-desktop-dashboard

A native Windows sidebar dashboard (Python + PySide6) with an Apple-style squircle look.
It docks to the left or right edge of the screen, 30% of the width and the full height, and keeps your
notes, calendar, tasks, the weather, the markets and your favourite apps one glance away. No browser, no server, no account.

![Dark mode](docs/screenshot-dark.png)

## Features

### Layout and look
- Frameless sidebar docked to the **left or right** edge: 30% of the screen width, full height (taskbar excluded); it re-docks by itself when screens change
- Apple-style **squircle** cards and iOS-style app icons; the SiDD icon is on every window and popup
- Three appearances: **Dark** (default), **Light** and **Glass**, an Apple-style *liquid glass*:
  - the sidebar is transparent: whatever is behind it (windows, desktop) shows through, blurred by Windows (acrylic)
  - cards are glass panes with a **dynamic specular rim** and a soft sheen that follow the mouse pointer
  - a brighter top and a thin shadow on the bottom edge give the panes thickness
- Every card can be **collapsed** with its chevron, or **hidden** from the settings; the state is remembered
- **Drag a card by its title** to put it where you want, in the single column or, when widened, in either of the two columns (carousels stay in the wide row on top, in any order); the order is remembered and "Restore settings" resets it. Calendar and Tasks move together
- Optional "stay on the desktop, below other windows" mode
- Starts with Windows (optional), minimizes with the – button and closes with ✕
- **↔ Widen**: the sidebar grows to half the screen and the panels sit in **two columns** (carousels full width on top); press it again to go back to 30%
- **⛶ Full screen**: SiDD fills the screen (taskbar excluded) with no title bar, framed like one big card (glass, black or light edge depending on the appearance); press it again to dock it back to the edge
- The mouse wheel scrolls the sidebar, never switches tabs
- **Several screens**: in settings → General → Screen pick the main screen, a specific one, or "where the mouse is" (the shortcut brings SiDD to the screen you are using). If the chosen screen is unplugged SiDD moves to the main one and goes back when you plug it in again; detached, it opens maximized on the chosen screen
- Settings open **over the column**, with a **tab per panel** (General, Notes, Carousel, Calendar, Tasks, Meals, Weather, Markets, Apps); each tab can show or hide its panel. The app dock stays pinned at the bottom and, with the settings open, shows only on the Apps tab
- Errors (no connection, data not available) show as a small **red dot** next to the card title instead of filling the card; settings → "Export error log" saves the details
- If another program changes `data.json` (for example a script or an agent editing the notes), SiDD reloads it instead of overwriting it: before it saves it rereads the file and keeps both its own pending changes and the outside ones (if both touched the same part, the outside one wins), and the two never write at the same time
- **Global keyboard shortcut** to show or hide the sidebar (default Ctrl+Alt+D, change it or turn it off in the settings)
- **Report a bug** from the settings: write what went wrong and send it (or open a pre-filled GitHub issue)
- **Updates**: at start-up (and every 12 hours) SiDD checks the latest GitHub release; when there is a newer one an "Update to x.y" button appears, downloads the new `SiDD.exe`, swaps it in and restarts. You can also check by hand from the settings
- **Restore settings** puts every setting back to its default, keeping notes, tasks, apps and calendars
- Languages: Italiano, English, Français, Español, 中文

### Notes
- Coloured sticky notes (yellow, pink, mint, blue), saved automatically while you type
- New notes get a **random colour**, never the same as the last one
- Change the colour with the dots, delete with confirmation

### Carousel
- Photos and videos from a folder (subfolders included): the current one in the middle, the previous and next ones on the sides
- ‹ › to browse (or click a side), 🎲 for a **random** file of the folder, play/pause, change every 5 s to 1 minute or never
- **Click** the middle one to open the photo or video in its usual app
- A **note for each file**, beside it: shown when SiDD is widened (↔) or detached (⛶). Note style: Glass, Dark, Light or Paper
- **More than one carousel**, each on its own folder (settings → Carousel → "+ Carousel"); rename or remove them there
- Movies: the title is read from the file name; optionally the **official poster from Wikipedia** (resized and kept in the data folder), otherwise a poster image in the movie's folder, otherwise the Windows thumbnail. Extras and samples are skipped
- Hidden until you switch it on (settings → Carousel)

### Calendar
- **Google Calendar** sync through the secret iCal address (read-only, several calendars supported, refresh every 5 minutes)
- Compact month view: the current month stands out, days of other months are faded, today is a filled circle
- Dots under the days with **events** (blue) and **tasks due** (orange)
- Agenda of the selected day; + opens Google Calendar to create an event
- **Click an event** to open it where it lives: the event itself in Google Calendar, that day in Outlook, or iCloud Calendar
- The mouse wheel scrolls the sidebar, never the month
- Today's date is shown under the title

### Tasks
- Quick add with an optional **due date**; overdue tasks turn red, due tasks show in the calendar too
- Tick to complete, "Clear" removes completed tasks
- Right-click to edit, send to Google Calendar or delete
- **This week** tab: the calendar events from Monday to Sunday; events with the same name are grouped ("Mon/Wed/Fri · 15:00", "5 times", "every day")
- Right-click a calendar event in **This week** to open its web page or delete it. For grouped events, pick an occurrence by date. Recurring events offer **Only this event** and **This and following events**.

### Meals
- A **weekly meal plan**: breakfast, lunch, snack, dinner and a **late snack after dinner** for each day (empty meals take no room), with **different portions for each person** who eats (you name them in the settings). The late snack belongs to the date of the dinner before it, even when it is eaten after midnight
- Pick a day with the chips; double-click a meal to change the dish, the days, the ingredients and each person's portion, right-click for more
- A meal can repeat on several days (the daily snack is one meal), and a **free meal** shows in the plan but stays off the shopping list
- **Shopping** tab: the list is **worked out from the plan** and updates by itself: every ingredient summed over people and days, grouped by aisle, rounded up to the pack size you set
- **Weekend prep**: what you cook ahead (pulses, meat sauce, gnocchi…) goes on the list once, as raw ingredients; meals that use it mark those ingredients as "prep." so they are not counted twice
- Tick what you **already have at home** to take it off the list; **Copy** it to the clipboard or write it into a "Shopping" **note**
- Hidden until you switch it on (settings → Meals)

- **Foods to avoid** (settings → Meals): allergies and things nobody eats; a meal that contains one is refused, by the app and by agents
- **One or two weeks** (settings → Meals → Weeks in the plan): with 2, the plan is a rotation, week 1 and week 2 alternating week by week. Each meal and each weekend prep belongs to one week. This plan is the **model**
- **A calendar of meals by date**: the model generates, from the diet start, a calendar (at least 4 weeks ahead, extending itself). The Meals panel shows it a week at a time with arrows, with the date on every day, today circled and the next meal highlighted. Changing a meal on one date only changes that date (marked ✎ CHANGED; right-click → "Back to the plan" undoes it); changing the model updates the days from today on that were not changed by hand, and past days never change
- **Moving around**: ‹ › go back or forward a week, on the same day; on a Sunday › goes to the next Monday and on a Monday ‹ goes to the Sunday before. With the keyboard, ← → move one day at a time, across weeks. "Today" comes back to today; after midnight it is still the day of the dinner while its late snack is due (until 2:00)
- The **shopping list** is worked out for a range of dates (by default the week you are looking at; pick other dates in the Shopping tab)
- **Diet start**: the calendar can start from a date and a first meal (`set_start_date`, for example 2026-12-10 dinner). The two rotation weeks are then counted from there (week 1 begins on the first Monday on or after it), meals before the start are neither shown nor bought
- **Calories**: an agent records them per person on a meal of the plan or of one date; the panel shows them on each meal and the **total of the day** (marked partial while some meal has none). They are dropped when the dish or its portions change. SiDD does not estimate them itself

### Agents
- `sidd_api.py` lets an AI agent (or a script) read and change SiDD with plain functions, names in English: `get_plan`, `set_meal`, `get_calendar`, `set_day_meal`, `clear_day_meal`, `set_start_date`, `set_calories`, `calorie_count`, `set_portion`, `get_shopping_list`, `set_at_home`, `add_person`, `set_avoid_list`, `list_notes`, `add_note`, `append_to_note`, `list_tasks`, `add_task`, `complete_task`, `list_carousels`, `set_file_note`, `add_market`, `add_app`, `set_location`, `show_panel`, `close`… (`python sidd_api.py list-tools` prints all of them with their parameters)
- Meals use the slots `breakfast`, `lunch`, `snack`, `dinner`, `late_snack` (in that order of the day). The plan functions (`set_meal`, `set_portion`…) edit the **model**; `get_calendar`, `set_day_meal` and `clear_day_meal` work on single dates, and `get_shopping_list` takes `from`/`to`. Each calendar entry carries a time (13:00, 16:30, 20:00, 22:30) for agents that copy the diet into another calendar. `set_calories` and `calorie_count` record and read the calories
- `python sidd_api.py call get_plan '{"day": "mon"}'` — answers are always JSON (`{"ok": true, …}` or `{"ok": false, "error": …}`)
- Writes are all-or-nothing (temporary file + replace, the previous version stays in `data.bak.json`), one at a time (a small lock file next to `data.json`) and are redone if the file changes meanwhile; SiDD reloads `data.json` by itself, so the change shows at once
- `python sidd_api.py close` closes a running SiDD (it saves first)
- The same registry is meant to sit behind an MCP server later

### Weather
- Current conditions, feels-like temperature, wind, humidity and a **6-day forecast**
- Search your city in the settings; data from [Open-Meteo](https://open-meteo.com) (free, no API key), refreshed every 30 minutes

### Markets
- Pick one or more instruments in the settings: **S&P 500, Nasdaq 100, Dow Jones, FTSE MIB, Bitcoin, Gold, commodities (S&P GSCI), MSCI World, S&P 500 ex-tech, China (Shanghai), emerging markets**
- **Add your own**: any Yahoo Finance symbol (stocks such as `AAPL` or `ENI.MI`, ETFs, currencies such as `EURUSD=X`, crypto such as `ETH-USD`), shown in its own currency
- With more than one, the card shows **browser-style tabs**, labelled with the full name or the symbol; they scroll when they don't fit
- Value and change over **3 days, this month, 1 year, 5 years and 10 years**; click a range to change the chart
- Guide lines for each range (days, weeks, quarters, years) and the dates at both ends
- **Click the chart to set a bookmark** on a date: it stays there when you switch instrument or range and shows the change since then; click again to remove it
- Data from Yahoo Finance with Stooq as fallback, **downloaded once a day** and saved in `market_cache.json` in the data folder: SiDD shows it at once when it starts, even offline, and keeps the last copy if a download fails. The ↻ button downloads again right away

![Markets](docs/screenshot-markets.png)

### App launcher
- One-click tiles for **programs, files and links** (also URI schemes such as `spotify:` or `steam://`), with their system icons
- Links to well-known sites (about 160: LinkedIn, Gmail, GitHub, YouTube, Netflix, Amazon…) get the **brand colour** of the site; other sites show their own **favicon**, downloaded once from the site itself and kept in the data folder
- Tiles align to the right when the sidebar is docked right
- Press the ⚙ gear to enter **configuration mode**: add programs or links, right-click a tile to move, rename or remove it
- Built-in tiles (below) can be removed the same way, with a right-click or a click in configuration mode; they come back from the settings
- Built-in apps you can switch on in the settings:
  - **Epic Pen**
  - **Windows screenshot** (Snipping Tool)
  - **Favourite music app**: VLC, iTunes or Spotify (with its logo)
  - **Favourite AI assistant**: Claude, ChatGPT, Gemini, Copilot or Perplexity, each with its logo; it opens the desktop app when it is installed, the website otherwise
  - your own apps through `config.local.json` (see below), also tiles that open a small **menu of choices** (for example several profiles or versions of the same program)

### Privacy
- Everything stays on your PC in `%APPDATA%\SiDD\data.json` (settings → "Data folder")
- To keep the data somewhere else, put the folder path in a `sidd_dir.txt` next to `SiDD.exe` (and `sidd_api.py`); `python move_data.py <folder>` copies the data there and writes the file. Needed when a packaged app such as Claude for Windows sees its own private `%APPDATA%`: agents would write there and SiDD would never see it. `sidd_dir.txt` and the `data/` folder are ignored by git
- The only connections are to Google Calendar (your iCal address), Open-Meteo (weather for the location you set), Yahoo Finance/Stooq (market data), the GitHub API (update check), the sites you add as app links (once, to get their icon), Wikipedia (only if you switch on carousel posters: the movie titles taken from your file names) and, only when you send a bug report, the report form service

![Settings](docs/screenshot-settings.png)

## Build

Requires Windows and Python 3.10+ (`build.bat` offers to install it with winget).

```bat
build.bat
```

It creates a virtual environment in `.build`, builds `SiDD.exe` with PyInstaller, adds a desktop shortcut and a startup entry, then opens the app.
To run from source: `run-from-source.bat` (after one build) or `python sidd.py`.

Windows may show "Windows protected your PC" because the exe is not signed: "More info" → "Run anyway".

## Connect Google Calendar

1. Open calendar.google.com → ⚙ → Settings, pick your calendar on the left.
2. Under "Integrate calendar", copy the **Secret address in iCal format**.
3. In SiDD press ⚙ → "Connect Google Calendar" and paste it (one address per line for several calendars).

The secret address gives access to your calendar: do not share it.

### Enable direct deletion in SiDD

The iCal address provides read access. With that connection alone, complete the deletion in the web calendar when SiDD opens it.

To delete writable Google Calendar events directly from the Task card, enable the Google Calendar API in a Google Cloud project and create a [Desktop app OAuth client](https://developers.google.com/identity/protocols/oauth2/native-app). If the OAuth app is in testing, add your account as a test user. Download the client JSON as `google-calendar-oauth.json` next to `SiDD.exe` (or `sidd.py`). The first direct deletion prompts for Google authorization. SiDD keeps the authorization in memory for the current session. Calendars without write access and recurrence rules that require provider handling open in the browser.

## Personal built-in apps

Copy `config.example.json` to `config.local.json` next to `SiDD.exe` to add your own built-in apps. `config.local.json` is ignored by git.

A preset has either a `path` (file, program or link) or a list of `choices`: each choice has a `label` shown in the menu, a `path`, optional `args` and an optional `check` path that must exist for the choice to be enabled.

## Files

| File | What it is |
| --- | --- |
| `sidd.py` | the whole app |
| `meals.py` | meal plan format and the shopping list worked out from it (no Qt) |
| `sidd_api.py` | the functions agents use to read and change SiDD (no Qt): `python sidd_api.py list-tools` |
| `datadir.py` | where the data lives (`sidd_dir.txt`), how SiDD and `sidd_api.py` take turns writing `data.json` and merge changes (no Qt) |
| `move_data.py` | copies the data to another folder and points SiDD and `sidd_api.py` to it |
| `media.py` | carousel: photos and videos in a folder and readable movie titles from file names (no Qt) |
| `brands.py` | brand colours of well-known sites for the app tiles |
| `tests/` | tests of the meal plan and calendar, the shopping list, the carousel and the agent functions: `python -m unittest discover tests` |
| `glass.py` | liquid glass panels (specular rim and sheen that follow the pointer) |
| `i18n.py` | translations |
| `build.bat` | builds `SiDD.exe` and the shortcuts |
| `sidd.spec` | the PyInstaller recipe `build.bat` uses (trims unused Qt parts, bundles `icon.ico`) |
| `run-from-source.bat` | runs `sidd.py` without building |
| `config.example.json` | example of personal built-in apps |
| `icon.ico` | app icon (the exe, the shortcuts and every window) |

## Make it your own

SiDD is MIT-licensed: fork it, change it (by hand or with your favourite AI coding assistant) and build it with `build.bat`.
Almost everything lives in `sidd.py`, with comments.

Builds you make yourself **do not update automatically**, so an official release can never overwrite your changes.
To ship updates for your own fork, add your repository to `config.local.json` next to `SiDD.exe`:

```json
{ "update_repo": "your-name/your-fork" }
```

## Releasing an update

Official builds read two settings from `official.py`, which is not in git and exists only on the maintainer's PC:

```python
UPDATE_REPO = "owner/repo"                          # where updates come from
BUG_REPORT_URL = "https://formspree.io/f/your-form"  # where bug reports are sent
```

Bug reports go to a [Formspree](https://formspree.io) form: the maintainer's email address is stored only on Formspree, so it never appears in the app, in its traffic or in the source code. Without `BUG_REPORT_URL` the button opens a pre-filled GitHub issue instead.

1. Raise `APP_VERSION` in `sidd.py` and run `build.bat`.
2. Publish a GitHub release whose tag is the version and attach `SiDD.exe`:

```bat
gh release create v1.0.1 SiDD.exe --title "SiDD 1.0.1" --notes "What changed"
```

Installed copies find it at the next start-up. The check uses the public GitHub API, so the repository must be public.

## Translations

Strings live in `i18n.py`, keyed by the Italian text. Add a language to `LANGUAGES` and a column to each entry.

## License

MIT
