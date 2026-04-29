import heapq

class UniformCostSearch:
    def __init__(self, langar_kitchen, recipients):
        self.langar = langar_kitchen
        self.recipients = recipients
        
    def find_optimal_route(self, start_pos, target_positions):
        # Returns optimal order to serve recipients minimizing total distance
        # Using UCS for pathfinding between points
        
        results = []
        current_pos = start_pos
        unvisited = list(target_positions)
        
        while unvisited:
            best_next = None
            best_cost = float('inf')
            best_path = None
            
            for target in unvisited:
                path_cost, path = self.ucs_between_points(current_pos, target)
                if path_cost < best_cost:
                    best_cost = path_cost
                    best_next = target
                    best_path = path
            
            if best_next:
                results.append({
                    'target': best_next,
                    'cost': best_cost,
                    'path': best_path
                })
                current_pos = best_next
                unvisited.remove(best_next)
        
        return results
    
    def ucs_between_points(self, start, goal):
        # Grid-based UCS from start to goal
        frontier = [(0, start, [start])]
        explored = set()
        
        while frontier:
            cost, current, path = heapq.heappop(frontier)
            
            if current == goal:
                return cost, path
            
            if current in explored:
                continue
                
            explored.add(current)
            
            # Get neighbors (4-directional grid movement)
            neighbors = self.get_neighbors(current)
            for neighbor in neighbors:
                if neighbor not in explored:
                    new_cost = cost + 1  # uniform step cost
                    new_path = path + [neighbor]
                    heapq.heappush(frontier, (new_cost, neighbor, new_path))
        
        return float('inf'), []
    
    def get_neighbors(self, position):
        x, y = position
        neighbors = []
        for dx, dy in [(0,1), (1,0), (0,-1), (-1,0)]:
            nx, ny = x + dx, y + dy
            if 0 <= nx <= 20 and 0 <= ny <= 20:  # Grid bounds
                neighbors.append((nx, ny))
        return neighbors
    
    def calculate_delivery_schedule(self, recipient_list):
        # Calculate delivery order minimizing total travel time
        start = (self.langar.x, self.langar.y)
        targets = [(r.x, r.y) for r in recipient_list]
        route = self.find_optimal_route(start, targets)
        
        total_cost = sum(step['cost'] for step in route)
        return route, total_cost