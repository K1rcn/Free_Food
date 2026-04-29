# models/langar.py
# Clean LangarKitchen model used by GUI and algorithms

class LangarKitchen:
    def __init__(self, id, x, y, capacity, cooking_time_per_meal=1.0, operating_hours=24):
        self.id = id
        self.x = x
        self.y = y
        self.capacity = capacity
        self.cooking_time_per_meal = cooking_time_per_meal
        self.operating_hours = operating_hours

        # current state
        self.current_load = 0  # meals currently prepared/allocated
        self.total_served = 0  # cumulative meals served

    def can_serve(self, meals):
        """Return True if the kitchen can serve the requested number of meals now."""
        return (self.current_load + meals) <= self.capacity

    def serve(self, meals):
        """Allocate/serve meals. Returns True if served, False otherwise."""
        if not self.can_serve(meals):
            return False
        self.current_load += meals
        self.total_served += meals
        return True

    def remaining_capacity(self):
        """Meals remaining that can be prepared/allocated."""
        return max(0, self.capacity - self.current_load)

    def calculate_distance(self, target_x, target_y):
        """Euclidean distance from the kitchen to a target point."""
        dx = self.x - target_x
        dy = self.y - target_y
        return (dx * dx + dy * dy) ** 0.5

    def reset(self):
        """Reset current state (useful before a new distribution run)."""
        self.current_load = 0
        self.total_served = 0

    def __repr__(self):
        return f"<LangarKitchen id={self.id} pos=({self.x},{self.y}) capacity={self.capacity} current_load={self.current_load}>"