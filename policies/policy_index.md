# ShopSmart Policy Index (RAG Master)

**Chatbot Instructions:**
Use this document as the master entry point for determining return eligibility and policy enforcement. Locate the specific product in the Master Table below to find its specific policy file. Platform-Wide Rules apply universally. Use the Chatbot Decision Tree to sequentially process any customer return request.

## Master Table

| Product | Policy File | Return Window | Accepted Reason Codes | Refund Type | Restocking Fee | Key Rule |
|---------|-------------|---------------|-----------------------|-------------|----------------|----------|
| NovaStar X20 Smartphone | `product_01_novastar_x20.md` | 15 days | wrong_item, defective, damaged_in_transit, not_as_described, changed_mind, missing_parts | Full refund | 15% (if opened + changed_mind) | Registered IMEI = non-returnable |
| TechBook Pro 15 Laptop | `product_02_techbook_pro15.md` | 30 days | All | Full refund | 0% | Accidental damage not covered |
| SoundWave ANC Headphones | `product_03_soundwave_anc.md` | 30 days | All | Full refund | 0% | Cushions/cables covered by warranty |
| SwiftStride Runner Shoes | `product_04_swiftstride_shoes.md` | 30 days | wrong_item, defective, not_as_described | Full refund | 0% | Outsole outdoor wear = rejected |
| BrewMaster Coffee Maker | `product_05_brewmaster_coffee.md` | 30 days | All | Full refund | 0% | Coffee/water residue = rejected (hygiene) |
| Art of Clean Code (Book) | `product_06_art_of_clean_code.md` | 7 days | wrong_item, damaged_in_transit | Store credit | 0% | Shrink wrap removed = rejected |
| ErgoPlus Office Chair | `product_07_ergoplus_chair.md` | 30 days | All | Full refund | 0% | Bolt inserted/assembled = rejected |
| GlowLab Skincare Set | `product_08_glowlab_skincare.md` | 15 days | wrong_item, defective, damaged_in_transit | Store credit | 0% | Broken seal on any single item voids set |
| Cyber Quest 2025 | `product_09_cyber_quest_2025.md` | 15 days | wrong_item, defective, damaged_in_transit | Store credit | 0% | DL code scratched/redeemed = rejected |
| SteelEdge Knife Set | `product_10_steeldge_knife_set.md` | 30 days | All | Full refund | 0% | Block + all 8 pieces must be present |

## Platform-Wide Rules That Override Product Policies
1. **Delivery Date Anchor:** The return window strictly begins on the `actual_delivery_date`, never the order placement date.
2. **Platform Guarantee:** Platform-fulfilled items have guaranteed return acceptance if stated condition policies are met.
3. **Universal Non-Returnables:** Perishables, custom items, redeemed digital codes, and hazardous materials are universally non-returnable.
4. **Condition is King:** If an item does not meet the specified condition requirement in its policy file, the return must be rejected, regardless of the timeframe.
5. **Warranty Distinction:** Claims for defects arising *after* the return window closes but within the warranty period must be directed to manufacturer warranty claims, not platform returns.

## Chatbot Decision Tree for Return Requests
Follow this exact logic for every return request:

```text
[START] Customer requests return for Item X
  │
  ├──► 1. Is the item marked as Delivered in the database?
  │     ├── NO: Inform customer they must wait for delivery to initiate a return. [STOP]
  │     └── YES: Proceed to 2.
  │
  ├──► 2. Is today's date within the specific Return Window (calculated from delivery date)?
  │     ├── NO: Reject request. "Return window has expired." Offer warranty info if applicable. [STOP]
  │     └── YES: Proceed to 3.
  │
  ├──► 3. Ask customer for Return Reason. Is the selected Reason Code accepted for this product?
  │     ├── NO: Reject request. "This item cannot be returned for that reason." [STOP]
  │     └── YES: Proceed to 4.
  │
  ├──► 4. Ask customer to verify Item Condition against the Product's Special Rules. Does it meet requirements?
  │     ├── NO (e.g., shoe worn outside, chair assembled): Reject request based on Special Rule. [STOP]
  │     └── YES: Proceed to 5.
  │
  └──► 5. [APPROVE RETURN] Provide specific Refund Type (Full / Store Credit), note any Restocking Fees, and provide Shipping Instructions based on the specific product policy. [END]
```