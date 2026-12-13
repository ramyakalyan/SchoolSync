# SchoolSync

SchoolSync turns scattered school and extracurricular messages into a weekly family plan. A parent can see what to pack tomorrow, who is handling each task, which payments need attention and where the calendar overlaps.

Built for Week 1 of the Agentic AI Bootcamp, this Streamlit project uses transparent English-language rules. It runs without an AI service, API keys or connections to school accounts.

## Try the family demo

Start on **Sunday Reset**. The planning date is Sunday, December 13, 2026, even if you open the app months later. The sample family has elementary grade kids, AB and PB.

1. Open **Duplicate reminders consolidated** to compare the library notices. Check off the shared task in **Tomorrow’s Backpack** and see it move to Completed in **Action Center**.
2. Select **AB** and **PB** in **My Kids** to compare their homework. Each view includes shared responsibilities.
3. Open **What did I almost miss?** to review the permission slips and overdue tuition. Check **Family Calendar** for the Saturday swim lesson and birthday party.
4. Choose **Share the load** to review suggested assignments. Use **Share weekly summary** to copy or download the plan.
5. Choose **Settings → Reset demo → Start fresh demo** to start over. This sets aside the prior demo state and leaves other datasets alone.

## Features

| Area | What parents can do |
| --- | --- |
| Sunday Reset | Review tomorrow’s checklist, open tasks, repeat reminders and required unpaid amounts. |
| My Kids | Switch between each child and the combined family view. |
| Action Center | Assign, complete, reopen, snooze, dismiss and restore tasks. Check missing dates against original notices. |
| Family Calendar | Review recurring activities, new times, cancellations and potential or confirmed conflicts. |
| School Inbox | Search and filter original messages. Paste a notice or preview a CSV upload. |
| Expenses | Compare per-child and family charges, identify unknown amounts and record payments. |
| Settings | Change the planning date, dataset, caregiver names and weekly activities. |

## Screenshots

The screenshot below shows the original seven-day plan with synthetic data. The current app opens the planner on a dedicated Sunday Reset page. See the [Sunday Reset design reference](Assets/Sunday_Reset_Mockup.png) for the illustrated layout.

![Earlier SchoolSync weekly plan with separate sections for preparation, shopping, appointments, payments and conflicts](Assets/Weekly_Plan_Preview.png)

## Technology stack

| Component | Role |
| --- | --- |
| Python 3.13 and Streamlit | Interactive pages, forms and session state in `app.py` |
| Pandas | CSV ingestion, date filtering and tabular data |
| Plotly | Expense visualization |
| Python standard library and SQLite | Planning rules in `planner.py`, `reset.py` and `family.py`, plus local state in `storage.py` |
| CSS and PNG assets | Layout, typography and illustrations in `style.css`, `Assets/` and `.streamlit/config.toml` |

## Installation

Clone the repository and open a terminal in its root directory. Use Python 3.13. The app creates SQLite files automatically in a writable location. All required Python packages are listed in [requirements.txt](requirements.txt).

### Windows PowerShell

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8513
```

### Linux

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8513
```

Open [SchoolSync locally](http://127.0.0.1:8513). On subsequent launches, run only the last command for your platform. Press Ctrl+C to stop the server.

## Streamlit Community Cloud

Once the release files are on GitHub, follow the [Community Cloud deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy). Select the SchoolSync repository, branch `main` and entry point `app.py`. Choose Python **3.13** under **Advanced settings**. No secrets are required for the synthetic demo.

Keep the capitalization of `Assets/` and `Data/` exactly as shown. Deploy the root `requirements.txt` and `.streamlit/config.toml` along with the code, CSS, PNGs and CSVs. Use synthetic data only on public deployments. Treat cloud disk storage as temporary.

## Data and privacy

| Dataset | Source | Notices |
| --- | --- | ---: |
| Family Demo | [SchoolSync_Demo.csv](Data/SchoolSync_Demo.csv) | 35 |
| Extended Test Dataset | [SchoolSync_AB_PB.csv](Data/SchoolSync_AB_PB.csv) | 75 |

The app combines the selected CSV with notices added in that workspace. Only notices received by the planning date feed the plan. Viewing later messages in School Inbox does not change that cutoff. Original CSVs remain read-only.

**CSV uploads.** Download the template from **School Inbox → Upload CSV**. Use the nine headers, unique IDs without the reserved `LOCAL-` prefix, YYYY-MM-DD dates, 24-hour times and child labels AB, PB or Both. Only Attachment_Type may be blank. Upload UTF-8 CSV files of up to 500 notices and 2 MB.

**Returning to a workspace.** Save the private code from Settings before closing or refreshing the browser. Anyone with the code can restore that workspace on the same server while its database exists. For an uploaded dataset, restore the workspace and upload the identical file again. Changes to file contents create a separate inbox.

**Local storage.** SQLite stores added notices, settings, assignments, completion and payment decisions. The files are unencrypted. To keep them outside a synced project folder, set `SCHOOLSYNC_DB` to a file path in an existing private writable directory before starting the app. Local owners upgrading from the original database layout can set `SCHOOLSYNC_OWNER_KEY` to a random secret of 32–128 characters and enter it under **Restore workspace**. Keep this local option disabled on public deployments.

## Tests

With the virtual environment active, run the following from the project root.

```bash
python -m unittest test_demo test_family test_notices test_reset
python test_schoolsync.py
```

The tests use temporary databases. To verify the sample data, run `python generate_demo_data.py` and `python generate_data.py`. Each generator checks an existing file and creates it only if missing.

## Known limitations

- Rule-based extraction can miss unfamiliar phrasing or combine similar reminders. Check ambiguous dates, charges and appointment times against the original message.
- The planner supports two child aliases. Assignment suggestions cannot check external work calendars.
- Marking a payment records a decision. The app does not transfer money, read attachments, send messages or sync external calendars.
- Workspace codes provide access to local state without account authentication. Resetting the demo does not erase old database files. Use fictional examples for evaluation.
