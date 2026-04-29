# LANGAR - Food Distribution Simulation

Lightweight simulation and comparison of delivery algorithms for Langar (free meal) distribution.

Features
- Scenario-based simulation (15+ JSON scenarios in `scenarios/`).
- Algorithms implemented: Uniform Cost Search (UCS), A* (astar_plan), Minimax spoilage agent, Genetic Algorithm (GA), Hill Climb.
- Spoilage and wait-time modelling, delivery visualization via SVG in the Flask UI.
- Results saved to `results/` and comparison plots via Matplotlib.

Quick start
1. Create a Python 3.10+ virtual environment.
2. Install dependencies:

   pip install -r requirements.txt

3. Run locally:

   python run_app.py

4. Open http://localhost:5000 in your browser.

Repository layout
- `app.py` - main Flask app, simulation engine and algorithm orchestrator
- `algorithms/` - algorithm modules (UCS, minimax_spoilage, GA/hill climb in app.py)
- `models/` - `LangarKitchen` and `Recipient` models
- `scenarios/` - JSON scenario files
- `results/` - saved run results
- `templates/` and `static/` - web UI

Algorithm notes
- UCS: grid-based uniform-cost planner used to pick nearest next recipient (baseline).
- A*: implemented in `app.py` as `astar_plan`, uses heuristic and precomputed pairwise distances.
- GA: permutation-based genetic optimizer (`ga_optimize` in `app.py`) optimizing served meals vs wastage and distance.

License & credits
This project was adapted and cleaned; include your own license if desired.

---
If you want, I can create a GitHub repo for you or prepare the push commands. I cannot push to your GitHub automatically without credentials; follow the guide in `UPLOAD_GUIDE.md` to upload.
