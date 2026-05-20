# V52 - Deterministic Locator Contract + Portable Model Validation

## Why this build exists

Earlier versions used strong guards, but an LLM/self-heal step could still occasionally choose a locator that looked syntactically valid but was semantically wrong. Example: a password method could point to a login button selector. V52 adds a deterministic contract layer so the LLM can suggest intent, but it cannot silently finalize an unsafe locator or wrong method-to-locator mapping.

## New deterministic rule

Every generated or reused page method must satisfy this contract:

```text
Functional step intent
  -> correct page method
      -> exactly one approved pageObject locator key
          -> locator text/semantic signal must match the step target
```

For example:

```text
Step: Enter password as 'secret_sauce'
Expected strong term: password
Approved locator must contain or semantically represent: password
Rejected locator examples: loginButton, usernameInput, cartIcon
```

## What is deterministic now

1. Reusable method selection is checked before use.
2. A method with the correct name but wrong locator is repaired instead of reused blindly.
3. New locators are selected in this order:
   - existing safe locator from pageObjects
   - accessibility/DOM candidate from guided capture or DOM inventory
   - known stable semantic fallback
   - heuristic fallback with review reason
4. After LLM/self-heal/runtime repair, the contract is checked again.
5. The model validation matrix now contains locator contract columns.

## New report

```text
output/generated/reports/locator_contract_guard.json
```

This report shows any method-to-locator repairs performed by the deterministic guard.

## New Model Validation Matrix columns

```text
locator_contract_valid
locator_contract_score
locator_contract_reason
locator_contract_expected_terms
locator_contract_matched_terms
locator_contract_negative_terms
```

These make hallucination easier to show to management. If the LLM chose a wrong locator, the matrix will show the expected terms and why it was rejected.

## Portable validation schema

```text
output/generated/reports/portable_model_validation_schema.json
```

This schema lets another framework plug into the same validation dashboard by providing a traceability-like JSON with these fields:

```json
{
  "step_id": "STEP_001",
  "input_step": "Enter username as standard_user",
  "actual_call": "await loginPage.enterUsername('standard_user');",
  "expected_call": "await loginPage.enterUsername('standard_user');",
  "expected_page": "LoginPage",
  "expected_method": "enterUsername",
  "expected_locator_key": "userNameInput",
  "retrieved_context": ["pages/LoginPage.js", "pageObjects/LoginPage.js"]
}
```

## Management explanation

V52 reduces hallucination by moving final control away from the LLM. The LLM can help interpret business intent, but deterministic contracts decide whether page methods and locators are allowed into the framework. The validation matrix is now a governance artifact that shows retrieval quality, generation quality, automation correctness, execution reliability, and locator-contract safety.
