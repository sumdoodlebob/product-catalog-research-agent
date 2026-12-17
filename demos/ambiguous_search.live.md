Live run using deepseek-flash.

```
User> Find an LED panel.
Call> search_products {"query": "LED panel"}
Agent> I'll search for LED panels.
Result> needs_clarification
Agent> 1. LED Panel Light 18W (LMP-LED-18W, P-0032)
2. LED Panel Light 36W (LMP-LED-36W, P-0033)
Which product did you mean? Reply with its option number or name.
User> The second one.
Choice> get_product_details {"product_id": "P-0033"}
Result> ok
Agent> LED Panel Light 36W (P-0033) — MYR 48.00 per PCS, stock 190. Recessed square LED panel, 36 watt, 4000K neutral white.
```
