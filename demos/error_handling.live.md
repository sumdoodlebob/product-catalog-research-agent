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
User> Add one.
Call> add_to_shortlist {"product_id": "P-0001", "quantity": 1}
Result> added
Agent> Added 1 × Hex Bolt M12 x 50mm (P-0001).
User> Add zero more.
Agent> I can't add zero — shortlist quantities must be a positive whole number (at least 1). Your shortlist is unchanged: 1 × Hex Bolt M12 x 50mm (P-0001).
User> Show my shortlist.
Call> get_shortlist {}
Result> ok
Agent> **Your shortlist**

| Item | Qty | Unit price | Line total |
|---|---|---|---|
| Hex Bolt M12 x 50mm (P-0001) | 1 | MYR 1.85 | MYR 1.85 |

**Total: MYR 1.85**
```
