class UtilityBasedAgent:
    def __init__(self, langar_kitchen, recipients):
        self.langar = langar_kitchen
        self.recipients = recipients
        self.served_recipients = []
        
    def calculate_utility(self, recipient):
        # Higher utility = should be served first
        need_score = recipient.calculate_need_score()
        
        # Distance factor (closer is better)
        distance = self.langar.calculate_distance(recipient.x, recipient.y)
        distance_factor = 1.0 / (distance + 1)
        
        # Waiting time factor (longer wait = higher priority)
        wait_factor = min(recipient.waiting_time / 60.0, 1.0)
        
        # Combined utility
        utility = (need_score * 0.5) + (distance_factor * 0.3) + (wait_factor * 0.2)
        return utility
    
    def select_next_recipient(self):
        # Choose recipient with highest utility
        eligible = [r for r in self.recipients if not r.is_served]
        if not eligible:
            return None
        
        best_recipient = max(eligible, key=lambda r: self.calculate_utility(r))
        return best_recipient
    
    def distribute_food(self, meals_per_person=1):
        distribution_log = []
        
        while True:
            next_recipient = self.select_next_recipient()
            if not next_recipient:
                break
            
            meals_needed = next_recipient.family_size * meals_per_person
            
            if self.langar.can_serve(meals_needed):
                self.langar.serve(meals_needed)
                next_recipient.is_served = True
                next_recipient.food_received = meals_needed
                distribution_log.append({
                    'recipient_id': next_recipient.id,
                    'meals': meals_needed,
                    'utility': self.calculate_utility(next_recipient),
                    'need_score': next_recipient.calculate_need_score()
                })
            else:
                # Langar capacity exhausted
                break
        
        return distribution_log
    
    def calculate_fairness_metric(self):
        # Measure how fairly food was distributed
        need_scores = [r.calculate_need_score() for r in self.recipients]
        served_status = [1 if r.is_served else 0 for r in self.recipients]
        
        if not need_scores:
            return 0
        
        # Correlation between need and service
        served_need = [need_scores[i] for i in range(len(need_scores)) if served_status[i]]
        if not served_need:
            return 0
            
        avg_need_served = sum(served_need) / len(served_need)
        avg_need_all = sum(need_scores) / len(need_scores)
        
        fairness = avg_need_served / avg_need_all if avg_need_all > 0 else 0
        return min(fairness, 1.0)