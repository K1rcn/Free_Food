"""
LANGAR Food Distribution - Clean Flask App
No authentication, no sessions, no user management.
Just pure food distribution algorithm comparison and simulation.
"""

import os
import json
import datetime
import time as _time
import math
import heapq
import random
import uuid
import threading
import io
from flask import Flask, render_template, request, jsonify, send_from_directory, Response
from werkzeug.utils import secure_filename
import matplotlib
import matplotlib.pyplot as plt

# Import models and algorithms
from models.langar import LangarKitchen
from models.recipient import Recipient
from algorithms.uniform_cost_search import UniformCostSearch
from algorithms.minimax_spoilage import MinimaxSpoilageAgent

# ============================================================================
# FLASK APP SETUP
# ============================================================================

app = Flask(__name__)
app.secret_key = 'langar-demo-secret'

# ============================================================================
# CONFIGURATION
# ============================================================================

SCENARIOS_DIR = os.path.join(os.path.dirname(__file__), 'scenarios')
RESULTS_DIR = os.path.join(os.path.dirname(__file__), 'results')
os.makedirs(RESULTS_DIR, exist_ok=True)

COST_PER_MEAL_PKR = 200.0  # Pakistani Rupees per meal
SPEED_KMPH = 40.0  # Default delivery speed

# ============================================================================
# HELPER: HAVERSINE DISTANCE
# ============================================================================

def haversine_km(a, b):
    """Compute distance between two points in kilometers.

    For the LANGAR demo we use simple Euclidean distance on the scenario grid (units are treated
    as kilometers). The previous haversine implementation interpreted small integer grid
    coordinates as degrees which produced very large distances (thousands of km) and therefore
    huge travel times and excessive spoilage. Using Euclidean distance keeps distances sensible
    for the toy scenarios.
    """
    dx = a[0] - b[0]
    dy = a[1] - b[1]
    return math.hypot(dx, dy)

# ============================================================================
# SCENARIO MANAGEMENT
# ============================================================================

def resolve_scenario_path(scenario_file):
    """Resolve scenario file path, handling missing .json and aliases."""
    if not scenario_file or scenario_file in ('default', 'default_scenario'):
        files = [f for f in os.listdir(SCENARIOS_DIR) if f.endswith('.json')]
        if files:
            return os.path.join(SCENARIOS_DIR, files[0]), files[0]
        return None, None
    
    p = os.path.join(SCENARIOS_DIR, scenario_file)
    if os.path.exists(p):
        return p, scenario_file
    
    if not scenario_file.endswith('.json'):
        alt = scenario_file + '.json'
        p2 = os.path.join(SCENARIOS_DIR, alt)
        if os.path.exists(p2):
            return p2, alt
    
    try:
        for fname in os.listdir(SCENARIOS_DIR):
            if fname.startswith(scenario_file):
                return os.path.join(SCENARIOS_DIR, fname), fname
    except Exception:
        pass
    
    return None, None

def list_available_scenarios():
    """Return list of available scenario filenames."""
    try:
        return [f for f in os.listdir(SCENARIOS_DIR) if f.endswith('.json')]
    except Exception:
        return []

# ============================================================================
# SIMULATION ENGINE
# ============================================================================

def simulate_delivery(langar, recipients_order, meals_per_person, spoilage_rate, speed_kmph=SPEED_KMPH):
    """
    Simulate delivery route with spoilage, travel time, and waiting time.
    Uses normalized spoilage (accepts percent or fraction) and exponential decay
    during travel/service to avoid runaway linear losses.
    Returns dict with metrics: total_wasted, wastage_pct, distance_traveled_km, route_coords, served_locations.
    """
    # Normalize spoilage_rate: accept either fraction (0.0-1.0) or percentage (0-100)
    if spoilage_rate is None:
        spoilage_rate = 0.05
    try:
        sr = float(spoilage_rate)
    except Exception:
        sr = 0.05
    if sr > 1.0:
        # treat as percentage value (e.g. 5 -> 5%)
        sr = sr / 100.0
    # clamp to sensible range (0% - 100% per hour)
    sr = max(0.0, min(sr, 1.0))
    spoilage_rate = sr

    prepared = langar.capacity
    initial_prepared = prepared
    total_wasted = 0.0
    total_distance = 0.0
    current_pos = (langar.x, langar.y)
    cumulative_time_h = 0.0
    served_list = []
    route_coords = [(current_pos[0], current_pos[1])]
    served_locations = []

    langar.total_served = 0
    try:
        langar.current_load = 0
    except Exception:
        pass

    for r in recipients_order:
        # Travel
        dist_km = haversine_km(current_pos, (r.x, r.y))
        travel_time_h = dist_km / speed_kmph if speed_kmph > 0 else 0
        cumulative_time_h += travel_time_h
        total_distance += dist_km

        # Spoilage during travel (use exponential decay model to avoid huge linear losses)
        if travel_time_h > 0 and prepared > 0 and spoilage_rate > 0:
            spoil_fraction = 1.0 - math.exp(-spoilage_rate * travel_time_h)
            spoil_amount = prepared * spoil_fraction
        else:
            spoil_amount = 0.0
        spoil_amount = min(spoil_amount, prepared)
        prepared -= spoil_amount
        total_wasted += spoil_amount

        # Serve
        meals_needed = r.family_size * meals_per_person
        served = min(prepared, meals_needed)
        prepared -= served
        langar.total_served += served
        r.food_received = served
        r.is_served = (served >= meals_needed)
        r.waiting_time = cumulative_time_h * 60

        if r.is_served:
            served_list.append(r.id)

        served_locations.append({
            'id': r.id,
            'lat': r.y,
            'lon': r.x,
            'served': r.is_served,
            'meals': int(r.food_received),
            'wait_mins': r.waiting_time
        })

        # Service time (3 minutes per stop)
        service_time_h = 3.0 / 60.0
        cumulative_time_h += service_time_h

        # Spoilage during service (use small exponential decay)
        if service_time_h > 0 and prepared > 0 and spoilage_rate > 0:
            spoil_fraction_svc = 1.0 - math.exp(-spoilage_rate * service_time_h)
            spoil_during_service = prepared * spoil_fraction_svc
        else:
            spoil_during_service = 0.0
        spoil_during_service = min(spoil_during_service, prepared)
        prepared -= spoil_during_service
        total_wasted += spoil_during_service

        current_pos = (r.x, r.y)
        route_coords.append((current_pos[0], current_pos[1]))

    wastage_pct = (total_wasted / (initial_prepared or 1)) * 100
    return {
        'served_list': served_list,
        'served_locations': served_locations,
        'total_wasted': total_wasted,
        'wastage_pct': wastage_pct,
        'distance_traveled_km': total_distance,
        'final_prepared': prepared,
        'route_coords': route_coords
    }

# ============================================================================
# ALGORITHMS
# ============================================================================

def astar_plan(langar, recipients, meals_per_person, spoilage_rate, heuristic_weight=1.0, speed_kmph=SPEED_KMPH, max_nodes=50000):
    """A* planner with informed search over delivery routes."""
    idx_map = {i: r for i, r in enumerate(recipients)}
    start_pos = (langar.x, langar.y)
    
    def dist(a, b):
        return haversine_km(a, b)
    
    # Precompute distances
    points = { -1: start_pos }
    for i, r in idx_map.items():
        points[i] = (r.x, r.y)
    dists = {}
    for i, pi in points.items():
        for j, pj in points.items():
            if i == j:
                continue
            dists[(i,j)] = dist(pi, pj)
    
    def heuristic(curr_idx, remaining):
        if not remaining:
            return 0.0
        rem = set(remaining)
        cur = curr_idx
        est = 0.0
        while rem:
            nearest = min(rem, key=lambda x: dists.get((cur,x), dists.get((x,cur), 0)))
            est += dists.get((cur, nearest), dists.get((nearest, cur), 0))
            cur = nearest
            rem.remove(nearest)
        urg_sum = sum((10 - idx_map[i].urgency_score) for i in remaining) / (len(remaining) or 1)
        urg_pen = heuristic_weight * (urg_sum * 0.01)
        return est + urg_pen
    
    # A* search
    start_state = (-1, tuple(sorted(idx_map.keys())))
    pq = []
    heapq.heappush(pq, (heuristic(-1, start_state[1]), 0.0, -1, start_state[1], []))
    visited = {}
    nodes_expanded = 0
    
    while pq and nodes_expanded < max_nodes:
        f, g, cur_idx, remaining_tuple, path = heapq.heappop(pq)
        nodes_expanded += 1
        
        if not remaining_tuple:
            return [idx_map[i] for i in path], nodes_expanded
        
        state_key = (cur_idx, remaining_tuple)
        if state_key in visited and visited[state_key] <= g:
            continue
        visited[state_key] = g
        
        for next_idx in remaining_tuple:
            next_remaining = tuple(x for x in remaining_tuple if x != next_idx)
            travel = dists.get((cur_idx, next_idx), dists.get((next_idx, cur_idx), 0))
            ng = g + travel
            h = heuristic(next_idx, next_remaining)
            nf = ng + h
            heapq.heappush(pq, (nf, ng, next_idx, next_remaining, path + [next_idx]))
    
    # Fallback
    order = sorted(idx_map.values(), key=lambda r: (haversine_km(start_pos, (r.x, r.y)), -r.urgency_score))
    return order, nodes_expanded
    #GENETIC ALGO
def ga_optimize(langar, recipients, meals_per_person, spoilage_rate, population=50, generations=30, mutation_rate=0.02, speed_kmph=SPEED_KMPH):
    """Genetic Algorithm optimizer for delivery sequences."""
    def fitness(order_indices):
        rec_copies = [Recipient(r.id, r.x, r.y, r.income_level, r.family_size, r.urgency_score) for r in recipients]
        langar_copy = LangarKitchen(langar.id, langar.x, langar.capacity, 1, 24)
        order = [rec_copies[i] for i in order_indices]
        sim = simulate_delivery(langar_copy, order, meals_per_person, spoilage_rate, speed_kmph)
        score = (langar_copy.total_served * 10.0) - (sim.get('wastage_pct', 0.0) * 5.0) - (sim.get('distance_traveled_km', 0.0) * 0.1)
        return score, sim
    
    n = len(recipients)
    if n <= 1:
        return recipients, 0
    
    pop = [random.sample(range(n), n) for _ in range(population)]
    evals = 0
    best = None
    best_score = -1e9
    
    for gen in range(generations):
        scored = []
        for individual in pop:
            sc, sim = fitness(individual)
            scored.append((sc, individual))
            evals += 1
            if sc > best_score:
                best_score = sc
                best = individual[:]
        
        scored.sort(reverse=True, key=lambda x: x[0])
        elite_count = max(1, int(0.05 * population))
        new_pop = [ind for (_s, ind) in scored[:elite_count]]
        
        while len(new_pop) < population:
            a = random.choice(scored)[1]
            b = random.choice(scored)[1]
            
            if random.random() < 0.7:  # crossover_rate
                i, j = sorted(random.sample(range(n), 2))
                child = [-1]*n
                child[i:j+1] = a[i:j+1]
                fill = [x for x in b if x not in child]
                ptr = 0
                for k in range(n):
                    if child[k] == -1:
                        child[k] = fill[ptr]
                        ptr += 1
            else:
                child = a[:]
            
            if random.random() < mutation_rate:
                i, j = random.sample(range(n), 2)
                child[i], child[j] = child[j], child[i]
            
            new_pop.append(child)
        
        pop = new_pop
    
    if best is None:
        best = pop[0]
    recs_ordered = [recipients[i] for i in best]
    return recs_ordered, evals

def hill_climb_optimize(langar, recipients, meals_per_person, spoilage_rate, max_iters=200, speed_kmph=SPEED_KMPH):
    """Hill Climbing local search for delivery sequences."""
    n = len(recipients)
    if n <= 1:
        return recipients, 0
    
    start = sorted(recipients, key=lambda r: (-r.urgency_score, haversine_km((langar.x, langar.y), (r.x, r.y))))
    best = start[:]
    
    def score_for(order):
        langar_copy = LangarKitchen(langar.id, langar.x, langar.y, langar.capacity, 1, 24)
        rec_copies = [Recipient(r.id, r.x, r.y, r.income_level, r.family_size, r.urgency_score) for r in order]
        sim = simulate_delivery(langar_copy, rec_copies, meals_per_person, spoilage_rate, speed_kmph)
        return (langar_copy.total_served * 100.0) - sim.get('wastage_pct', 0.0) - sim.get('distance_traveled_km', 0.0)
    
    best_score = score_for(best)
    evals = 1
    improved = True
    it = 0
    
    while improved and it < max_iters:
        improved = False
        it += 1
        for i in range(n-1):
            for j in range(i+1, n):
                candidate = best[:]
                candidate[i], candidate[j] = candidate[j], candidate[i]
                sc = score_for(candidate)
                evals += 1
                if sc > best_score:
                    best_score = sc
                    best = candidate
                    improved = True
                    break
            if improved:
                break
    
    return best, evals

# ============================================================================
# COMPARISON & METRICS
# ============================================================================

def compute_compare_metrics(scenario_file, params):
    """Run multiple algorithms on scenario and compute comparison metrics."""
    path, used_filename = resolve_scenario_path(scenario_file)
    if not path:
        return None
    
    try:
        with open(path, 'r', encoding='utf-8') as f:
            scen = json.load(f)
    except Exception:
        return None
    
    # Extract parameters
    meals = int(params.get('meals', 1))
    spoilage = float(params.get('spoilage', 0.1))
    speed_kmph = float(params.get('speed_kmph', SPEED_KMPH))
    
    # Create kitchen
    langar_data = scen['langar']
    if isinstance(langar_data, list):
        lk = langar_data[0]
        base_langar_kwargs = (lk['id'], lk['x'], lk['capacity'], 1, 24)
    else:
        base_langar_kwargs = (langar_data['id'], langar_data['x'], langar_data['y'], langar_data['capacity'], 1, 24)
    
    # Create recipients
    base_recipients = []
    for r in scen.get('recipients', []):
        rec = Recipient(r['id'], r['x'], r['y'], r.get('income_level', 3), r.get('family_size', 1), r.get('urgency_score', 0))
        rec.location = r.get('location')
        base_recipients.append(rec)
    
    algorithms = ['UCS', 'Minimax', 'Astar', 'GA', 'HillClimb']
    results = {}
    
    for algo in algorithms:
        langar = LangarKitchen(*base_langar_kwargs)
        recipients = [Recipient(r.id, r.x, r.y, r.income_level, r.family_size, r.urgency_score) for r in base_recipients]
        for i, br in enumerate(base_recipients):
            recipients[i].location = br.location
        
        t0 = _time.time()
        order = []
        nodes_expanded = 0
        
        if algo == 'UCS':
            ucs = UniformCostSearch(langar, recipients)
            targets = [(r.x, r.y) for r in recipients]
            route = ucs.find_optimal_route((langar.x, langar.y), targets)
            for step in route:
                tx, ty = step['target']
                for r in recipients:
                    if (r.x, r.y) == (tx, ty):
                        order.append(r)
        elif algo == 'Minimax':
            order = sorted(recipients, key=lambda x: x.urgency_score, reverse=True)
        elif algo == 'Astar':
            order, nodes = astar_plan(langar, recipients, meals, spoilage, 1.0, speed_kmph)
            nodes_expanded = nodes
        elif algo == 'GA':
            order, evals = ga_optimize(langar, recipients, meals, spoilage, 50, 20, 0.01, speed_kmph)
            nodes_expanded = evals
        elif algo == 'HillClimb':
            order, evals = hill_climb_optimize(langar, recipients, meals, spoilage, 200, speed_kmph)
            nodes_expanded = evals
        else:
            order = recipients[:]
        
        # Simulate
        sim = simulate_delivery(langar, order, meals, spoilage, speed_kmph)
        served_objs = [r for r in recipients if r.is_served]
        avg_wait = sum((r.waiting_time for r in recipients), 0.0) / (len(recipients) or 1)
        avg_wait_served = sum((r.waiting_time for r in served_objs), 0.0) / (len(served_objs) or 1)
        
        t1 = _time.time()
        elapsed = t1 - t0
        
        results[algo] = {
            'total_meals': langar.total_served,
            'total_cost_pkr': langar.total_served * COST_PER_MEAL_PKR,
            'wastage_pct': sim.get('wastage_pct', 0.0),
            'distance_km': sim.get('distance_traveled_km', 0.0),
            'avg_wait_mins_all': avg_wait,
            'avg_wait_mins_served': avg_wait_served,
            'served_count': len(sim.get('served_list', [])),
            'nodes_expanded': nodes_expanded,
            'time_sec': elapsed,
            'route_coords': sim.get('route_coords', []),
            'served_locations': sim.get('served_locations', [])
        }
    
    # Scoring
    weights = {'meals': 0.4, 'wastage': 0.15, 'wait': 0.2, 'distance': 0.15, 'served_count': 0.1}
    meals_vals = [v['total_meals'] for v in results.values()]
    wast_vals = [v['wastage_pct'] for v in results.values()]
    wait_vals = [v['avg_wait_mins_all'] for v in results.values()]
    dist_vals = [v['distance_km'] for v in results.values()]
    served_counts = [v['served_count'] for v in results.values()]
    
    def norm_higher_better(vals, val):
        maxv = max(vals) or 1
        return float(val) / float(maxv)
    
    def norm_lower_better(vals, val):
        minv = min(vals) or 1e-6
        if val <= 0:
            return 1.0
        return float(minv) / float(val)
    
    scores = {}
    for algo, v in results.items():
        s_meals = norm_higher_better(meals_vals, v['total_meals'])
        s_wast = norm_lower_better(wast_vals, v['wastage_pct'])
        s_wait = norm_lower_better(wait_vals, v['avg_wait_mins_all'])
        s_dist = norm_lower_better(dist_vals, v['distance_km'])
        s_served = norm_higher_better(served_counts, v['served_count'])
        score = (s_meals * weights['meals'] + s_wast * weights['wastage'] + s_wait * weights['wait'] + s_dist * weights['distance'] + s_served * weights['served_count'])
        scores[algo] = round(score, 4)
    
    algo_rows = []
    for algo, v in results.items():
        algo_rows.append({
            'algorithm': algo,
            'total_meals': v['total_meals'],
            'total_cost_pkr': round(v['total_cost_pkr'], 2),
            'wastage_pct': round(v['wastage_pct'], 2),
            'distance_km': round(v['distance_km'], 2),
            'avg_wait_mins_all': round(v['avg_wait_mins_all'], 2),
            'served_count': v['served_count'],
            'nodes_expanded': v.get('nodes_expanded', 0),
            'time_sec': round(v['time_sec'], 3),
            'score': scores.get(algo, 0.0)
        })
    
    algo_rows = sorted(algo_rows, key=lambda x: x['score'], reverse=True)
    best_algo = max(scores.items(), key=lambda x: x[1])[0] if scores else 'UCS'
    
    return {'results': results, 'algo_rows': algo_rows, 'best': best_algo, 'scores': scores}

# ============================================================================
# ROUTES: PAGES
# ============================================================================

@app.route('/')
def index():
    """Home page with scenario list."""
    scenarios = []
    for fname in os.listdir(SCENARIOS_DIR):
        if fname.endswith('.json'):
            try:
                with open(os.path.join(SCENARIOS_DIR, fname), 'r') as f:
                    data = json.load(f)
                    scenarios.append({'file': fname, 'name': data.get('name', fname.replace('.json', ''))})
            except Exception:
                scenarios.append({'file': fname, 'name': fname.replace('.json', '')})
    return render_template('index.html', scenarios=scenarios)

@app.route('/results/<path:result_file>')
def view_results(result_file):
    """View saved results."""
    path = os.path.join(RESULTS_DIR, result_file)
    if not os.path.exists(path):
        return "Result not found", 404
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # Build a list compatible with the `results.html` template which expects
    # a list of result metadata dictionaries.
    try:
        st = os.stat(path)
        size_kb = round(st.st_size / 1024, 2)
    except Exception:
        size_kb = None

    result_entry = {
        'name': result_file,
        'scenario': data.get('scenario', 'unknown'),
        'algorithm': data.get('results', {}).get('algorithm', ''),
        'timestamp': data.get('results', {}).get('timestamp', ''),
        'size': size_kb
    }

    return render_template('results.html', results=[result_entry], scenario=data.get('scenario', 'unknown'))

# ============================================================================
# ROUTES: SCENARIO API
# ============================================================================

@app.route('/api/scenarios')
def api_scenarios():
    """Return available scenarios as JSON."""
    scenarios = []
    for fname in sorted(os.listdir(SCENARIOS_DIR)):
        if fname.endswith('.json'):
            try:
                with open(os.path.join(SCENARIOS_DIR, fname), 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    scenarios.append({
                        'file': fname,
                        'name': data.get('name', fname.replace('.json', ''))
                    })
            except Exception:
                scenarios.append({'file': fname, 'name': fname.replace('.json', '')})
    return jsonify({'scenarios': scenarios})

@app.route('/scenario/json/<path:filename>')
def scenario_json(filename):
    """Get scenario data as JSON."""
    path, used = resolve_scenario_path(filename)
    if not path:
        return jsonify({'error': 'not found'}), 404
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return jsonify(data)

@app.route('/scenario/<path:filename>')
def download_scenario(filename):
    """Download scenario file."""
    path, used = resolve_scenario_path(filename)
    if not path:
        return "Scenario not found", 404
    return send_from_directory(SCENARIOS_DIR, used, as_attachment=True)

# ============================================================================
# ROUTES: RUN/RESULTS
# ============================================================================

@app.route('/run', methods=['POST'])
def run():
    """Execute a single algorithm run on a scenario."""
    data = request.json or request.form
    filename = data.get('scenario')
    algorithm = data.get('algorithm', 'UCS')
    meals = int(data.get('meals', 1))
    spoilage = float(data.get('spoilage', 0.1))
    speed_kmph = float(data.get('speed_kmph', SPEED_KMPH))
    
    path, used_filename = resolve_scenario_path(filename)
    if not path:
        return jsonify({'error': 'scenario not found'}), 400
    
    with open(path, 'r', encoding='utf-8') as f:
        scenario = json.load(f)
    
    # Create kitchen
    langar_data = scenario['langar']
    if isinstance(langar_data, list):
        lk = langar_data[0]
        langar = LangarKitchen(lk['id'], lk['x'], lk['y'], lk['capacity'], 1, 24)
    else:
        langar = LangarKitchen(langar_data['id'], langar_data['x'], langar_data['y'], langar_data['capacity'], 1, 24)
    
    try:
        langar.reset()
    except Exception:
        pass
    
    # Create recipients
    recipients = []
    for r in scenario['recipients']:
        rec = Recipient(r['id'], r['x'], r['y'], r['income_level'], r['family_size'], r['urgency_score'])
        rec.location = r.get('location')
        recipients.append(rec)
    
    # Run algorithm
    t0 = _time.time()
    order = []
    nodes_expanded = 0
    
    if algorithm == 'UCS':
        ucs = UniformCostSearch(langar, recipients)
        targets = [(r.x, r.y) for r in recipients]
        route = ucs.find_optimal_route((langar.x, langar.y), targets)
        for step in route:
            tx, ty = step['target']
            for r in recipients:
                if (r.x, r.y) == (tx, ty):
                    order.append(r)
    elif algorithm == 'Minimax':
        order = sorted(recipients, key=lambda x: x.urgency_score, reverse=True)
    elif algorithm == 'Astar':
        order, nodes = astar_plan(langar, recipients, meals, spoilage, 1.0, speed_kmph)
        nodes_expanded = nodes
    elif algorithm == 'GA':
        order, evals = ga_optimize(langar, recipients, meals, spoilage, 50, 20, 0.01, speed_kmph)
        nodes_expanded = evals
    elif algorithm == 'HillClimb':
        order, evals = hill_climb_optimize(langar, recipients, meals, spoilage, 200, speed_kmph)
        nodes_expanded = evals
    else:
        order = recipients[:]
    
    # Simulate
    sim = simulate_delivery(langar, order, meals, spoilage, speed_kmph)
    
    t1 = _time.time()
    elapsed = t1 - t0
    
    # Compile results
    served_recipients = [r for r in recipients if r.is_served]
    all_waits = [r.waiting_time for r in recipients]
    served_waits = [r.waiting_time for r in served_recipients]
    avg_wait_all = sum(all_waits) / (len(all_waits) or 1)
    avg_wait_served = sum(served_waits) / (len(served_waits) or 1)
    
    results = {
        'timestamp': datetime.datetime.utcnow().isoformat(),
        'algorithm': algorithm,
        'total_meals': langar.total_served,
        'total_cost_pkr': langar.total_served * COST_PER_MEAL_PKR,
        'avg_wait_mins_all': avg_wait_all,
        'avg_wait_mins_served': avg_wait_served,
        'wastage_pct': sim['wastage_pct'],
        'distance_km': sim['distance_traveled_km'],
        'nodes_expanded': nodes_expanded,
        'time_sec': elapsed,
        'served': [r.id for r in recipients if r.is_served],
        'unserved': [r.id for r in recipients if not r.is_served],
        'log': [{'recipient': r.id, 'served': r.is_served, 'meals': int(r.food_received), 'wait_mins': r.waiting_time} for r in recipients],
        'route_coords': sim.get('route_coords', []),
        'served_locations': sim.get('served_locations', [])
    }
    
    # Save result
    outname = f"result_{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}.json"
    with open(os.path.join(RESULTS_DIR, outname), 'w', encoding='utf-8') as f:
        json.dump({'scenario': used_filename or filename, 'results': results}, f, indent=2)
    
    return jsonify(results)

@app.route('/results')
def results_list():
    """Render list of saved results in the results template (human-friendly)."""
    files = [f for f in os.listdir(RESULTS_DIR) if f.endswith('.json')]
    entries = []
    for fn in sorted(files, reverse=True):
        path = os.path.join(RESULTS_DIR, fn)
        try:
            st = os.stat(path)
            size_kb = round(st.st_size / 1024, 2)
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            res = data.get('results', {})
            entries.append({
                'name': fn,
                'scenario': data.get('scenario', 'unknown'),
                'algorithm': res.get('algorithm', ''),
                'timestamp': res.get('timestamp', ''),
                'size': size_kb
            })
        except Exception:
            entries.append({'name': fn, 'scenario': 'unknown', 'algorithm': '', 'timestamp': '', 'size': None})

    return render_template('results.html', results=entries)

# ============================================================================
# ROUTES: PLOT/VISUALIZATION
# ============================================================================

@app.route('/dashboard/compare_plot/<path:scenario_file>')
def dashboard_compare_plot(scenario_file):
    """Generate comparison plot as PNG or SVG."""
    params = request.args.to_dict()
    comp = compute_compare_metrics(scenario_file, params)
    if comp is None:
        return "Scenario not found", 404
    
    results = comp['results']
    algos = list(results.keys())
    meals = [results[a]['total_meals'] for a in algos]
    distance = [results[a]['distance_km'] for a in algos]
    wastage = [results[a]['wastage_pct'] for a in algos]
    served = [results[a]['served_count'] for a in algos]
    nodes = [results[a].get('nodes_expanded', 0) for a in algos]
    times = [results[a].get('time_sec', 0.0) for a in algos]
    
    try:
        matplotlib.use('Agg')
        fig, axes = plt.subplots(3, 2, figsize=(12, 10))
        x = range(len(algos))
        
        axes[0, 0].bar(x, meals, color='tab:blue')
        axes[0, 0].set_title('Total Meals')
        axes[0, 1].bar(x, served, color='tab:green')
        axes[0, 1].set_title('Recipients Served')
        axes[1, 0].bar(x, distance, color='tab:orange')
        axes[1, 0].set_title('Distance (km)')
        axes[1, 1].bar(x, wastage, color='tab:red')
        axes[1, 1].set_title('Wastage (%)')
        axes[2, 0].bar(x, nodes, color='tab:purple')
        axes[2, 0].set_title('Nodes Expanded')
        axes[2, 1].bar(x, times, color='tab:brown')
        axes[2, 1].set_title('Time (sec)')
        
        for ax in axes.flat:
            ax.set_xticks(x)
            ax.set_xticklabels(algos, rotation=45, ha='right')
        
        plt.tight_layout()
        buf = io.BytesIO()
        plt.savefig(buf, format='png')
        plt.close(fig)
        buf.seek(0)
        return Response(buf.getvalue(), mimetype='image/png')
    
    except Exception:
        return "Plot generation failed", 500

# ============================================================================
# RUN APP
# ============================================================================

if __name__ == '__main__':
    app.run(debug=True, port=5000)
