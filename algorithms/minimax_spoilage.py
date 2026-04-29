import math

class MinimaxSpoilageAgent:
    def __init__(self, langar_kitchen, recipients, spoilage_rate=0.1):
        self.langar = langar_kitchen
        self.recipients = recipients
        self.spoilage_rate = spoilage_rate  # Food spoils at this rate per hour
        self.time_elapsed = 0
        
    def evaluate_state(self, remaining_food, unserved_recipients):
        # Evaluation function for minimax
        if not unserved_recipients:
            return 100  # All served
        
        total_need = sum(r.calculate_need_score() for r in unserved_recipients)
        food_shortage = max(0, total_need - remaining_food)
        
        spoilage_loss = remaining_food * self.spoilage_rate * (self.time_elapsed / 24.0)
        
        score = - (food_shortage * 10 + spoilage_loss)
        return score
    
    def minimax_decision(self, depth, is_maximizing, remaining_food, unserved_recipients):
        # Maximizing player = Langar (wants to serve food)
        # Minimizing player = Nature/Spoilage (wants food to spoil)
        
        if depth == 0 or not unserved_recipients or remaining_food <= 0:
            return self.evaluate_state(remaining_food, unserved_recipients)
        
        if is_maximizing:
            max_eval = -math.inf
            # Try serving to different recipients
            for recipient in unserved_recipients[:5]:  # Limit branches
                meals_needed = recipient.family_size
                if meals_needed <= remaining_food:
                    new_remaining = remaining_food - meals_needed
                    new_unserved = [r for r in unserved_recipients if r.id != recipient.id]
                    eval_score = self.minimax_decision(depth - 1, False, new_remaining, new_unserved)
                    max_eval = max(max_eval, eval_score)
            return max_eval if max_eval != -math.inf else self.evaluate_state(remaining_food, unserved_recipients)
        else:
            min_eval = math.inf
            # Nature/spoilage reduces food
            spoilage_amount = remaining_food * self.spoilage_rate
            new_remaining = remaining_food - spoilage_amount
            if new_remaining < 0:
                new_remaining = 0
            eval_score = self.minimax_decision(depth - 1, True, new_remaining, unserved_recipients)
            min_eval = min(min_eval, eval_score)
            return min_eval
    
    def alpha_beta_decision(self, depth, alpha, beta, is_maximizing, remaining_food, unserved_recipients):
        # Optimized minimax with pruning
        
        if depth == 0 or not unserved_recipients or remaining_food <= 0:
            return self.evaluate_state(remaining_food, unserved_recipients)
        
        if is_maximizing:
            max_eval = -math.inf
            for recipient in unserved_recipients[:5]:
                meals_needed = recipient.family_size
                if meals_needed <= remaining_food:
                    new_remaining = remaining_food - meals_needed
                    new_unserved = [r for r in unserved_recipients if r.id != recipient.id]
                    eval_score = self.alpha_beta_decision(depth - 1, alpha, beta, False, new_remaining, new_unserved)
                    max_eval = max(max_eval, eval_score)
                    alpha = max(alpha, eval_score)
                    if beta <= alpha:
                        break
            return max_eval if max_eval != -math.inf else self.evaluate_state(remaining_food, unserved_recipients)
        else:
            min_eval = math.inf
            spoilage_amount = remaining_food * self.spoilage_rate
            new_remaining = remaining_food - spoilage_amount
            if new_remaining < 0:
                new_remaining = 0
            eval_score = self.alpha_beta_decision(depth - 1, alpha, beta, True, new_remaining, unserved_recipients)
            min_eval = min(min_eval, eval_score)
            beta = min(beta, eval_score)
            if beta <= alpha:
                return min_eval
            return min_eval
    
    def should_reduce_spoilage(self):
        # Decision based on minimax: should we change strategy?
        current_remaining = self.langar.remaining_capacity()
        unserved = [r for r in self.recipients if not r.is_served]
        
        score = self.minimax_decision(3, True, current_remaining, unserved)
        
        if score < -50:
            return True  # Spoilage is hurting us, change strategy
        return False