import unittest

from bubble_bloom import (DAILY_RENT, EVENTS, calculate_customers, default_state,
                           age_and_expire_stock, net_profit, stock_expiring_after_close,
                           price_multiplier, purchase_ingredients, purchase_one_cup_bundle,
                           refund_ingredient, resolve_day,
                           reached_goal, servings_available, servings_with_order)


class BubbleBloomLogicTests(unittest.TestCase):
    def test_new_game_has_starting_ingredients(self):
        state = default_state()
        self.assertEqual(state["coins"], 220)
        self.assertEqual(servings_available(state["inventory"]), 5)
        self.assertEqual(servings_with_order(state["inventory"], {"tea": 3}), 5)

    def test_selected_order_updates_predictable_cup_count(self):
        state = default_state()
        order = {"tea": 2, "milk": 0, "pearls": 1, "cups": 0}
        self.assertEqual(servings_with_order(state["inventory"], order), 6)

    def test_rainy_day_still_sells_some_drinks(self):
        state = default_state()
        result = resolve_day(state, next(event for event in EVENTS if event["name"] == "ฝนตกปรอย ๆ"), 6)
        self.assertGreater(result["sold"], 0)
        self.assertEqual(result["event"], "ฝนตกปรอย ๆ")

    def test_payday_has_more_walkins_but_month_end_keeps_normal_traffic(self):
        payday = next(event for event in EVENTS if event["name"] == "วันเงินเดือนออก")
        month_end = next(event for event in EVENTS if event["name"] == "วันสิ้นเดือน (สิ้นใจ)")
        self.assertGreater(payday["rent"], DAILY_RENT)
        normal = next(event for event in EVENTS if event["name"] == "วันปกติ")
        cheap_payday = calculate_customers(25, 1, payday["factor"], 6, capacity=10)
        cheap_month_end = calculate_customers(
            25, 1, month_end["factor"], 6, capacity=10,
            price_sensitivity=month_end["price_sensitivity"],
        )
        expensive_normal = calculate_customers(50, 1, normal["factor"], 6, capacity=10)
        expensive_month_end = calculate_customers(
            50, 1, month_end["factor"], 6, capacity=10,
            price_sensitivity=month_end["price_sensitivity"],
        )
        self.assertGreater(cheap_payday, cheap_month_end)
        self.assertGreaterEqual(cheap_month_end, 6)
        self.assertLess(expensive_month_end, expensive_normal)

    def test_very_high_price_can_leave_no_customers(self):
        month_end = next(event for event in EVENTS if event["name"] == "วันสิ้นเดือน (สิ้นใจ)")
        customers = calculate_customers(
            60, 1, month_end["factor"], 6, capacity=5,
            price_sensitivity=month_end["price_sensitivity"],
        )
        self.assertEqual(customers, 0)

    def test_customer_count_tracks_available_cups(self):
        fewer_cups = calculate_customers(37, 1, 1.0, 6, capacity=5)
        many_cups = calculate_customers(37, 1, 1.0, 6, capacity=10)
        self.assertEqual(many_cups, 6)
        self.assertGreater(many_cups, fewer_cups)

    def test_payday_with_cheap_price_and_ten_cups_draws_seven_or_eight(self):
        payday = next(event for event in EVENTS if event["name"] == "วันเงินเดือนออก")
        customers = calculate_customers(25, 1, payday["factor"], 6, capacity=10)
        self.assertIn(customers, (7, 8))

    def test_rain_reduces_walkins_without_changing_price(self):
        rain = next(event for event in EVENTS if event["name"] == "ฝนตกปรอย ๆ")
        normal = next(event for event in EVENTS if event["name"] == "วันปกติ")
        normal_count = calculate_customers(37, 1, normal["factor"], 6, capacity=10)
        rainy_count = calculate_customers(37, 1, rain["factor"], 6, capacity=10)
        self.assertLess(rainy_count, normal_count)

    def test_stock_leftover_when_demand_is_lower_than_capacity(self):
        state = default_state()
        state["inventory"] = {key: 12 for key in state["inventory"]}
        result = resolve_day(state, next(event for event in EVENTS if event["name"] == "ฝนตกปรอย ๆ"), 3)
        self.assertGreater(result["unsold_capacity"], 0)
        self.assertEqual(result["remaining"], result["unsold_capacity"])

    def test_price_changes_customer_interest(self):
        self.assertGreater(price_multiplier(25), price_multiplier(50))
        cheap = calculate_customers(25, 1, 1.0, 10)
        expensive = calculate_customers(50, 1, 1.0, 10)
        self.assertGreater(cheap, expensive)

    def test_sale_uses_only_available_stock(self):
        state = default_state()
        state["inventory"] = {"tea": 2, "milk": 3, "pearls": 5, "cups": 4}
        result = resolve_day(state, EVENTS[2], 20)
        self.assertLessEqual(result["sold"], 2)
        self.assertEqual(state["coins"], 220 + result["income"] - result["rent"])
        self.assertEqual(servings_available(state["inventory"]), 2 - result["sold"])

    def test_sale_records_a_day_and_moves_to_next_day(self):
        state = default_state()
        result = resolve_day(state, EVENTS[0], 10)
        self.assertEqual(result["day"], 1)
        self.assertEqual(state["day"], 2)
        self.assertEqual(len(state["history"]), 1)
        self.assertGreater(state["revenue"], 0)

    def test_skipping_stock_causes_daily_rent_loss(self):
        state = default_state()
        state["inventory"] = {key: 0 for key in state["inventory"]}
        result = resolve_day(state, EVENTS[0], 10)
        self.assertEqual(result["sold"], 0)
        self.assertEqual(result["daily_profit"], -DAILY_RENT)
        self.assertEqual(state["coins"], 220 - DAILY_RENT)

    def test_purchase_updates_cash_stock_and_expenses(self):
        state = default_state()
        success, cost = purchase_ingredients(state, {"tea": 2, "cups": 1})
        self.assertTrue(success)
        self.assertEqual(cost, 12)
        self.assertEqual(state["coins"], 208)
        self.assertEqual(state["inventory"]["tea"], 8)
        self.assertEqual(state["total_expenses"], 12)

    def test_one_cup_bundle_buys_each_ingredient_and_adds_one_cup(self):
        state = default_state()
        original = state["inventory"].copy()
        success, cost = purchase_one_cup_bundle(state)
        self.assertTrue(success)
        self.assertEqual(cost, 18)
        self.assertEqual(state["coins"], 202)
        self.assertEqual(servings_available(state["inventory"]), 6)
        for key in original:
            self.assertEqual(state["inventory"][key], original[key] + 1)

    def test_bundle_that_costs_more_than_cash_does_not_change_stock(self):
        state = default_state()
        state["coins"] = 17
        before = state["inventory"].copy()
        success, cost = purchase_one_cup_bundle(state)
        self.assertFalse(success)
        self.assertEqual(cost, 18)
        self.assertEqual(state["inventory"], before)
        self.assertEqual(state["coins"], 17)

    def test_minus_refunds_one_recent_purchase_immediately(self):
        state = default_state()
        basket = {key: 0 for key in state["inventory"]}
        purchase_ingredients(state, {"tea": 1})
        basket["tea"] += 1
        self.assertTrue(refund_ingredient(state, basket, "tea"))
        self.assertEqual(state["coins"], 220)
        self.assertEqual(state["inventory"]["tea"], 6)
        self.assertEqual(basket["tea"], 0)

    def test_purchase_over_budget_changes_nothing(self):
        state = default_state()
        before = state["inventory"].copy()
        success, cost = purchase_ingredients(state, {"tea": 100})
        self.assertFalse(success)
        self.assertGreater(cost, state["coins"])
        self.assertEqual(state["coins"], 220)
        self.assertEqual(state["inventory"], before)

    def test_leftover_ingredients_expire_after_two_days(self):
        state = default_state()
        state["inventory"] = {key: 0 for key in state["inventory"]}
        purchase_ingredients(state, {"tea": 2})

        first_close = age_and_expire_stock(state)
        self.assertEqual(first_close, {})
        self.assertEqual(state["inventory"]["tea"], 2)

        second_close = age_and_expire_stock(state)
        self.assertEqual(second_close, {"tea": 2})
        self.assertEqual(state["inventory"]["tea"], 0)
        self.assertEqual(state["total_waste"], 2)

    def test_one_day_before_expiry_is_reported_for_the_player(self):
        state = default_state()
        self.assertEqual(stock_expiring_after_close(state), {})
        age_and_expire_stock(state)
        expiring = stock_expiring_after_close(state)
        self.assertEqual(expiring, {"tea": 6, "milk": 6, "pearls": 5, "cups": 7})

    def test_profit_goal_uses_revenue_less_cost_and_rent(self):
        state = default_state()
        state["revenue"] = 350
        state["total_sales"] = 10
        state["total_rent"] = 50
        self.assertEqual(net_profit(state), 120)

    def test_win_target_counts_total_cash_including_initial_capital(self):
        self.assertFalse(reached_goal(499))
        self.assertTrue(reached_goal(500))


if __name__ == "__main__":
    unittest.main()
