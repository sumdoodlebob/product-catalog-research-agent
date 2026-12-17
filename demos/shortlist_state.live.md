Live run using deepseek-flash.

```
User> Show P-0001.
Call> get_product_details {"product_id": "P-0001"}
Result> ok
Agent> **P-0001 — Hex Bolt M12 x 50mm**

- **Code:** FST-HB-M12X50
- **Category:** Fasteners
- **Description:** Grade 8.8 zinc-plated hexagon head bolt, coarse thread, 50mm shank
- **Price:** MYR 1.85 per PCS
- **Stock:** 420 available

Would you like me to add this to your shortlist?
User> Show P-0004.
Call> get_product_details {"product_id": "P-0004"}
Result> ok
Agent> **P-0004 — Hex Nut M12**

- **Code:** FST-HN-M12
- **Category:** Fasteners
- **Description:** Grade 8 zinc-plated hexagon nut to suit M12 coarse thread
- **Price:** MYR 0.35 per PCS
- **Stock:** 2,400 available

This nut matches the M12 bolt from P-0001. Want me to add either to your shortlist?
User> Add 2 of P-0001.
Call> add_to_shortlist {"product_id": "P-0001", "quantity": 2}
Result> added
Agent> Added 2 × Hex Bolt M12 x 50mm (P-0001).
User> Add 3 of P-0004.
Call> add_to_shortlist {"product_id": "P-0004", "quantity": 3}
Result> added
Agent> Added 3 × Hex Nut M12 (P-0004).
User> Add another 4 of P-0001.
Call> add_to_shortlist {"product_id": "P-0001", "quantity": 4}
Result> added
Agent> Added 4 × Hex Bolt M12 x 50mm (P-0001).
User> Show my shortlist.
Call> get_shortlist {}
Result> ok
Agent> **Your shortlist**

| Item | Qty | Unit price | Line total |
|---|---|---|---|
| Hex Bolt M12 x 50mm (P-0001) | 6 | MYR 1.85 | MYR 11.10 |
| Hex Nut M12 (P-0004) | 3 | MYR 0.35 | MYR 1.05 |

**Total: MYR 12.15**
```
