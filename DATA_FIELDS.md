# Additional Makro fields
Keep original columns. Add explicit fields to detail or summary as appropriate.
## Inspection summary (one row per plant + Inspection No)
QC Section, Product Category, SPK No, First Pass (Yes/No), Recheck Required (Yes/No), Rework Required (Yes/No), Recheck Count, Rework Count, Final Approval Date, Approved By, Lead Time Target, Supplier Name, Lot Quantity, Rejected Quantity, Concession Approval No, Concession Expiry, Severity, CAPA ID.
## Test detail (one row per test attempt)
Test ID, Attempt No, Test DateTime, Unit, STD Min, STD Max, Specification Revision, Test Method, Instrument ID, Analyst ID, Sample ID, Test Stage, Result Type, Qualitative Criteria, Qualitative Pass, Measurement Uncertainty.
## Separate master tables
Product master: item code, QC section, category, plant, product family.
Specification master: item code, parameter, unit, limits, method, revision, effective dates.
Cost master: labor rate, consumable cost, rework cost, scrap cost.
CAPA: issue, root cause, correction, preventive action, owner, due date, verification, closure.
Do not infer First Pass from final acceptance or Frekuensi without validation. Do not invent missing specifications. Use explicit numeric limits and consistent units. Preserve IDs as text.
