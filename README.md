# Smart College Bus Management and Tracking System

A simple Flask + SQLite starter project for a college mini-project. It demonstrates route-wise bus information, regular passenger schedules, daily non-travelling updates, temporary time-slot changes with capacity checks, and driver-phone GPS sharing.

> **Project status:** This is a learning/demo base version. It is not a production-ready college transport system. The sample accounts and data are for local testing only.

## 1. Features in this starter

- Admin, student and driver login roles.
- Route-wise and time-slot-wise bus information.
- Regular student schedule with morning and evening journeys.
- Students are expected to travel by default on scheduled days.
- A student can mark a journey as **Not Travelling Today**.
- A student can temporarily switch to another slot on the same route.
- When a slot switch is accepted, the original slot count decreases and the selected slot count increases.
- Capacity is checked before the slot switch is saved.
- The regular schedule is not overwritten by a one-day update.
- Admin dashboard shows route-wise expected passenger counts and daily update summaries without displaying student names.
- Driver can share the phone's GPS location; students can view active bus locations on a map.

## 2. Technology

- Python 3.10 or later
- Flask
- SQLite
- HTML, CSS and JavaScript
- Leaflet and OpenStreetMap for the map view (loaded from public CDNs)

The project uses SQLite so that the base version can run without installing or configuring a separate database server.

## 3. Run locally

### Windows

1. Install Python 3.10 or later.
2. Extract or clone this project folder.
3. Open Command Prompt or the VS Code terminal inside the project folder.
4. Create a virtual environment:

   ```bash
   py -m venv .venv
   ```

5. Activate it:

   ```bash
   .venv\Scripts\activate
   ```

6. Install the dependency:

   ```bash
   pip install -r requirements.txt
   ```

7. Start the application:

   ```bash
   python app.py
   ```

8. Open `http://127.0.0.1:5000` in your browser.

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Then open `http://127.0.0.1:5000`.

The SQLite database (`bus_system.db`) and demo records are created automatically on the first run.

## 4. Demo login accounts

| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `admin123` |
| Student | `student1` | `student123` |
| Student | `student2` | `student123` |
| Student | `student3` | `student123` |
| Student | `student4` | `student123` |
| Driver | `driver1` | `driver123` |

The demo data contains Route A and Route B, three morning slots, three evening slots, sample buses and pickup stops. The driver demo account is assigned to one Route A morning bus.

**Do not use these sample passwords with real student data.** Add proper account management and change the development secret key before any shared deployment.

## 5. How to test the main workflow

### Test A — Not travelling

1. Log in as `student1`.
2. Open the student dashboard.
3. Under Morning Journey, select **Not travelling today**.
4. Log out and sign in as `admin`.
5. Check the Route A morning passenger count. It should be reduced by one for today's date.

### Test B — Temporary slot change

1. Sign in as `student1`.
2. Under Morning Journey, choose another slot from the dropdown.
3. Select **Request slot change**.
4. The app checks that the slot belongs to the same route and journey and has spare capacity.
5. The original slot count decreases by one and the selected slot count increases by one.
6. The student's regular schedule remains unchanged for the next scheduled day.

### Test C — Capacity validation

The sample bus capacities are set to 40 to make the first run easy to test. For a capacity test, change a bus capacity in the `buses` table to a small value, restart the app, and try to switch a student into a full slot. The app should reject the switch.

### Test D — Driver location sharing

1. Open the app on a phone or a browser that supports geolocation.
2. Sign in as `driver1`.
3. Select **Start location sharing** and allow location permission.
4. Sign in as a student assigned to Route A and view the Bus Location section.
5. Stop the trip from the driver dashboard when finished.

Browser geolocation generally requires `localhost` or an HTTPS connection. A phone accessing the app through a plain local-network HTTP address may block geolocation. A public map connection also requires internet access.

## 6. Important passenger-count logic

For each route, date, journey and slot:

```text
Expected Count = Regular Count - Not Travelling - Moved Out + Moved In
```

- **Regular Count** comes from the student's unchanged weekly schedule.
- **Not Travelling** subtracts a scheduled student from that day's slot.
- **Moved Out** subtracts a student from their regular slot after a confirmed temporary change.
- **Moved In** adds that student to the selected slot.

The app calculates the count from the regular records and the updates for the selected date. It does not permanently overwrite the regular passenger count. This prevents a Monday change from affecting Tuesday's schedule.

The current starter uses one bus per route and time slot. It verifies that the target slot has an assigned bus and that its expected count is below the bus capacity before a switch is accepted.

## 7. Project folders

```text
Smart_College_Bus_GitHub_Starter/
│
├── app.py                  # Flask routes, database, count logic and GPS endpoint
├── requirements.txt        # Python dependency
├── README.md               # Setup and test instructions
├── .gitignore              # Excludes local database and virtual environment
│
├── templates/
│   ├── base.html           # Shared layout
│   ├── login.html          # Login page
│   ├── student.html        # Student dashboard and slot updates
│   ├── admin.html          # Admin passenger-count dashboard
│   └── driver.html         # Driver GPS-sharing page
│
└── static/
    └── style.css           # Basic responsive styling
```

## 8. Current limitations and next development tasks

This base code is intentionally small. Before calling it a completed project, your team should add and test the following:

1. Admin forms to add, edit and deactivate students, routes, stops, buses and time slots. Demo records are currently inserted by the seed function in `app.py`.
2. Proper password change, account creation and password reset.
3. CSRF protection, stronger session settings, HTTPS and production secret management.
4. An admin-configurable deadline for daily updates and slot changes.
5. Atomic database transactions for simultaneous slot-switch requests, so two students cannot take the final available place at the same time.
6. A clear policy for bus breakdowns, unavailable trips and route/stop changes.
7. Actual boarding verification, if the college needs to know how many students physically boarded. The current count is an **expected passenger count**, not a confirmed boarding count.
8. Tests using the college's real routes, stops, timetables, bus capacities and operating rules.

## 9. GitHub upload

1. Create a new GitHub repository, for example `smart-college-bus-system`.
2. Upload the project files and folders from this starter folder.
3. Do not upload `.venv/`, `bus_system.db` or real student personal information.
4. Commit the changes with a message such as `Add Flask and SQLite project starter`.

## 10. Important design decisions

- The public route display shows bus numbers, slots and passenger counts; it does not publish student names.
- Student identity is still stored privately to authenticate updates and prevent duplicate changes.
- A slot change applies only to one date and one journey (morning or evening).
- A student can be counted in only one slot for the same journey and date.
- The student's regular schedule is used again on the next scheduled day.
- A switched-to slot must be for the same route and journey and must have capacity available.
- The sample app has one bus assigned to each route-slot combination. Multiple buses serving one route-slot can be added in a later version.
