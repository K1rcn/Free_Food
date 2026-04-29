class Recipient:
    def __init__(self, id, x, y, income_level, family_size, urgency_score):
        self.id = id
        self.x = x
        self.y = y
        self.income_level = income_level  # 1=lowest, 5=highest
        self.family_size = family_size
        self.urgency_score = urgency_score  # 1-10, higher = more urgent
        self.food_received = 0
        self.waiting_time = 0
        self.is_served = False
        
    def calculate_need_score(self):
        # Lower income + larger family + higher urgency = higher need
        income_factor = (6 - self.income_level) / 5.0
        family_factor = min(self.family_size / 10.0, 1.0)
        urgency_factor = self.urgency_score / 10.0
        return (income_factor * 0.4 + family_factor * 0.3 + urgency_factor * 0.3)
    
    def to_dict(self):
        return {
            'id': self.id,
            'x': self.x,
            'y': self.y,
            'income_level': self.income_level,
            'family_size': self.family_size,
            'urgency_score': self.urgency_score,
            'need_score': self.calculate_need_score()
        }