# Fraud Research Notes

What we know about real card fraud, where it comes from, and which simulator setting it feeds.
Strength: **A** = official/regulator data, **B** = card network or peer-reviewed, **C** = vendor or press (indicative only).

## 1. Overall numbers

| Fact | Source | Strength | Used for |
|---|---|---|---|
| US card fraud ≈ 11.0¢ per $100 of volume in 2023 (global 6.58¢) | Nilson Report via American Banker | C (secondary) | Context: real fraud is ~0.11% of value; our 0.38% of transactions is deliberately higher so models have enough fraud to learn from |
| 11% of US consumers reported credit card theft or fraud in 2021 (tripled from 2020) | Atlanta Fed SDCPC 2021 report, p.18 (`data/raw/sdcpc_2021_report.pdf`) | A | Upper bound on yearly share of cardholders hit |
| In 2016, remote (card-not-present) card fraud was $4.6B vs in-person $2.9B; in-person fell as chip use rose | Federal Reserve Payments Study, "Changes in U.S. Payments Fraud 2012–2016" | A | Online share of fraud ≥ ~60% even in 2016 |
| US card-not-present fraud rate trended up 2011–2021 | Kansas City Fed, Hayashi (May 2025) | A | Online share of fraud grows over time |
| 2023 debit card-present fraud (dual-message networks): counterfeit 8.0 bps, lost/stolen 4.8 bps | Kansas City Fed, Hayashi (Feb 2026), Charts 1–2 | A | Counterfeit is the bigger in-person fraud type, so it gets its own recipe |
| Average fraudulent credit card payment $128 vs $88 non-fraud (2016) | Atlanta Fed "Take on Payments" blog | A/B | Fraud amounts ≈ 1.45× normal on average, not 10× |

**Fraud channel mix (sensitivity test):** no source gives a recent US credit-card split, so the online share of fraud value is an assumption: base 70%, sensitivity runs at 60% and 85%.

## 2. Fraud types: how each one works

### Card testing / enumeration (online)
- Many card-not-present authorization attempts in a short time, often **$0 or tiny amounts**, many **declines**, often from the **same IP/device**. About 31% of suspected enumeration attempts used $0 authorizations. (Visa, B)
- "Account testing" = one or two low-amount charges at a merchant not involved in the original attack, to check the card works. (Visa guidance, B)
- If the card works, it's resold or used for larger purchases later. (C)
- **Signals:** burst count, decline rate, tiny amounts, same device across cards.

### Stolen physical card, lost or stolen (in-person)
- Can be used within minutes, until it's reported. Often a small test purchase first, then escalating spending. (C)
- Prefers purchases with no extra checks: contactless, in-store, ATM. (C)
- **The owner no longer has the card,** so the owner's own card spending **stops** once it's stolen.
- **Signals:** sudden in-person spending away from the owner's usual places, high-resale categories, escalation within the same day.

### Counterfeit / skimmed card (in-person): proposed 5th type
- Card data is copied by a **skimmer** (gas pumps were the most-attacked location in 2022–23) and written onto a fake magstripe card. (C, trade-press panel)
- Target 2013: 40M cards' magstripe data stolen from in-store terminals, sold in batches at $20–$100+ per card, typically cashed out on **electronics and gift cards**. (C, Krebs)
- **The owner still has the real card,** so the owner keeps shopping at home while the counterfeit is used somewhere else: **"impossible travel."**
- A counterfeit has no chip, so it shows up as a **swipe / chip fallback** on a card that normally uses chip or tap. (C)
- Counterfeit is the larger in-person fraud category in 2023 Fed data (8.0 vs 4.8 bps). (A)
- **Signals:** swipe on a chip-capable card, two locations far apart within a short time, gas station or electronics.

### Online stolen card number (card-not-present)
- Numbers, names and CVVs are stolen through **web skimming** (Magecart: British Airways, Ticketmaster, Newegg, 2018; skimming code on 100k+ sites) or phishing. US cards are especially valuable. (C)
- **Signals:** new device, shipping ZIP ≠ billing ZIP, AVS mismatch, high-resale online categories, CVV sometimes correct, because skimmers capture it.

### Account takeover (card-not-present)
- Typical sequence: **change a contact detail** (phone, email, address) → **login from a new device within ~24h** → **order to a new delivery address**. Only one field may change. (C, Ravelin)
- A purchase within minutes or hours of a reset from a new device is a high-confidence signal. A new shipping address **alone** is weak, because legitimate people ship to work, family and gift recipients. (C, Signifyd)
- Issuers watch address changes, especially when followed by a replacement-card request. (patent / Chase guidance, C)
- **2024 variant, digital wallet provisioning:** phished card details plus a one-time code get the card added to the fraudster's phone wallet, then used for **contactless in-store** purchases. (Singapore banks' association: 656 cases in Q4 2024; UK Which?; Krebs 2025; C)
- **Signals:** `days_since_address_change` small, new device, new shipping address, or a new wallet token followed by in-person taps.

## 3. Merchants and categories
- Commonly cited as fraud-prone: **electronics (5732), jewelry (5944), gift cards, digital goods / games, airline tickets**. These are easy to resell. Note: "high-risk MCC" lists differ by acquirer, and 5947 is "gift, card, novelty", not strictly gift cards. (C)
- Card testing hits **low-friction online merchants**, e.g. donation and subscription checkouts. (C)
- Gas stations: skimming location (counterfeit source) and pay-at-pump testing. (C)

## 4. Timing
- Fraud rate (fraud ÷ all) peaks **late at night** (Stripe 2017; Sift: 3 a.m.), because legitimate volume drops at night. Feedzai (2013 data) found the *count* of card-not-present fraud highest at noon–1 p.m. and card-present at 4–5 p.m. **Sources conflict,** so model fraud as slightly more night-heavy than legitimate spending, not night-only. (C)
- After compromise, fraud is fast: for ~78% of compromised accounts, the next 2 transactions happen the **same day**. (arXiv 2204.05265, B)
- November–December is peak fraud season (more volume to hide in). (C)

## 5. Detection practice (for features and evaluation)
- Real fraud detection has three linked problems: **class imbalance, concept drift, and verification latency** (labels arrive late, and mostly for flagged transactions). Dal Pozzolo et al., *IEEE TNNLS* 2018, 75M real transactions. (B) This justifies our time-based splits and label-delay setup.
- Signals are strongest **in combination** (device + address change + new shipping). No single rule is enough. (C)

## Sources
- Nilson via American Banker: https://www.americanbanker.com/payments/opinion/fraud-in-us-payments-is-escalating-heres-how-we-can-fix-it
- Nilson global 2023: https://nilsonreport.com/articles/card-fraud-losses-worldwide-in-2023/
- Fed Payments Study fraud 2012–2016: https://www.federalreserve.gov/publications/2018-payment-systems-fraud.htm
- Kansas City Fed, CNP fraud after chip migration (2025): https://www.kansascityfed.org/research/payments-system-research-briefings/card-not-present-fraud-rates-in-the-united-states-after-the-migration-to-chip-cards/
- Kansas City Fed, new CP/CNP fraud data (2026): https://www.kansascityfed.org/research/payments-system-research-briefings/new-data-on-card-present-and-card-not-present-fraud-rates-in-the-united-states/
- Atlanta Fed, fraud values above average: https://takeonpayments.frbatlanta.org/2018/12/card-fraud-values-often-above-average.html
- Visa, enumeration: https://corporate.visa.com/en/sites/visa-perspectives/security-trust/what-does-enumeration-mean-fraud.html
- Visa, anti-enumeration best practices: https://eu.review.visa.com/content/dam/VCOM/global/support-legal/documents/anti-enumeration-and-account-testing-best-practices-merchant.pdf
- J.P. Morgan, card testing: https://cws-main-ndc.jpmorgan.com/insights/payments/merchant-services/preventing-card-testing-attacks
- Krebs, Target cards on underground markets: https://krebsonsecurity.com/2013/12/cards-stolen-in-target-breach-flood-underground-markets/
- Tripwire, how stolen Target cards are used: https://www.tripwire.com/state-of-security/how-stolen-target-credit-cards-are-used-on-the-black-market
- Magecart / British Airways / Ticketmaster: https://www.csoonline.com/article/3305416/british-airways-hack-was-by-same-group-that-compromised-ticketmaster.html
- Gas pump skimming and fallback: https://www.atmmarketplace.com/articles/how-to-fight-back-against-atm-fraud/
- Ravelin, account takeover signals: https://www.ravelin.com/blog/six-ways-to-spot-account-takeover
- Signifyd, account takeover: https://www.signifyd.com/blog/account-takeover-fraud
- Krebs, phished data to Apple/Google wallets (2025): https://krebsonsecurity.com/2025/02/how-phished-data-turns-into-apple-google-wallets/
- Singapore banks, wallet provisioning scams: https://www.abs.org.sg/docs/library/major-card-issuing-banks-to-step-up-measures-to-combat-card-provisioning-scams.pdf
- Stripe fraud trends 2017: https://www.presseportal.de/en/download/document/5a2fe464400000661af61ea3-stripespotlight-fraudtrends2017.pdf
- Future information in fraud detection (arXiv 2204.05265): https://arxiv.org/pdf/2204.05265
- Dal Pozzolo et al. 2018: https://arxiv.org/pdf/1709.08920.pdf
