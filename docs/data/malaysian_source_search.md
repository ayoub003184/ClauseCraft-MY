# Search for Malaysian tenancy data

Dates of search: 2026-12-10 and 2026-12-12
Searched by: Team 1 Member 1
Purpose: find public Malaysian residential tenancy agreements or annotated Malaysian contract data that ClauseCraft-MY could use with clear permission.

## Result

No public, annotated dataset of Malaysian tenancy or lease agreements was found.
Related Malaysian legal NLP resources exist, but they cover court judgments, contract-law reasoning scenarios or news, not tenancy agreements.
No official government standard tenancy template was found: the proposed Residential Tenancy Act, which is expected to introduce one, was still a draft in sources dated mid-2026.

## Where we looked

| Channel | Query | What we found | Usable? |
| --- | --- | --- | --- |
| Web / Google Scholar | Malaysian legal NLP dataset | LegalSemi (54 Malaysian Contract Law scenarios with IRAC analysis), LIC (769 court cases on the Contracts Act), MEN (Malaysian English news NER) | No tenancy agreements; cite in literature review |
| Hugging Face | Malaysia tenancy agreement | malaysia-ai crawls (iProperty listings, Hansard), malaysia-kehakiman-ejudgement (court judgments) | No tenancy agreements |
| Web | Malaysia tenancy agreement corpus annotated research | Property-guide articles with sample agreements (NST, PropertyGuru, Maybank2u, SPEEDHOME); uploaded samples on Scribd | Samples exist, but no stated permission for research use or redistribution |
| Web | KPKT standard tenancy agreement / Residential Tenancy Act | News and law-firm notes on the proposed Act and its planned standard template | Template not published; Act not in force (as of mid-2026 sources) |
| Kaggle / web | Kaggle Malaysia legal documents dataset contracts | Court-judgment and Q&A datasets; no contracts | No |
| Web (Malay) | templat perjanjian sewa kediaman KPKT | Malay-language templates: UiTM staff housing agreement, Ministry of Health standard office-space lease (2023), PropCashflow sample; RTA consultation paper mentioning a planned template | Malay language is a future extension; reuse permission not stated |
| Web (Malay) | dataset perjanjian sewa rumah Malaysia korpus | No agreement dataset; IEEE DataPort has a Kuala Lumpur rental-price dataset (listings, not agreements) | No |
| Web (Malay) | contoh perjanjian sewa rumah PDF muat turun | Mostly Indonesian templates (Pasal, PIHAK KEDUA, Rupiah), which are a different language variety and jurisdiction | No |
| UiTM public download centre | residential tenancy agreement / perjanjian penyewaan rumah | A complete Malay-language blank residential tenancy form published for student housing use | Research candidate, but no explicit reuse/redistribution licence; do not commit the PDF |
| UiTM institutional repository | tenancy agreement appendix | A complete 2013 Sibu Rural District Council commercial tenancy appears inside a public thesis appendix | Useful Malaysian example, but it is commercial, contains real parties, and has no standalone redistribution licence |
| PKNS legal presentation | landlord and tenant rights | Malaysian tenancy-law overview confirming that no mandatory standard agreement exists | Reference only; not agreement training data |
| LHDN stamping manual | sewa / pajakan | Official description of tenancy/lease instrument types and stamping workflow | Reference only; no agreement text |

## Notes on Malay-language searching

- Searching in Malay is within scope, but agreements written in Malay or bilingual agreements are a future extension in `AI_PROJECT_BRIEF.md`, so they are recorded here and not added to v1.
- Malay queries return many Indonesian documents. Indonesian templates use different legal terms and law, so they must not be treated as Malaysian data.

## Sources

- LegalSemi: https://arxiv.org/abs/2406.13217
- LIC (Contracts Act Malaysia court cases): https://openreview.net/pdf?id=u6mtjoOLfT
- Malaysian English News (MEN) dataset: https://aclanthology.org/2024.lrec-main.959/
- malaysia-kehakiman-ejudgement (Hugging Face): https://huggingface.co/datasets/izardy/malaysia-kehakiman-ejudgement
- Residential Tenancy Act status: https://speedhome.com/blog/rta-tracker-all-languages and https://www.lowpartners.com/residential-tenancy-act-rta-malaysia-what-we-know-what-to-expect-and-how-it-will-reshape-the-rental-market/
- Proposed standard form agreement: https://www.skrine.com/insights/alerts/march-2022/ten-noteworthy-points-on-the-proposed-residential
- Malay-language templates: https://nr.uitm.edu.my/images/pdf/PERJANJIAN_PENYEWAAN_RUMAH_SEWA.pdf , https://propcashflow.my/ms/blog/contoh-perjanjian-sewa-rumah/
- UiTM repository appendix containing a Malaysian commercial tenancy: https://ir.uitm.edu.my/id/eprint/101976/1/101976.pdf
- PKNS landlord/tenant presentation: https://e-perundangan.pkns.gov.my/img/Right%20and%20Liabilities%20of%20Landlord%20and%20Tenant.pptx.pdf
- LHDN tenancy/lease stamping manual: https://stamps.hasil.gov.my/stamps/files/announcement/1766953180.pdf
- Kuala Lumpur rental-price dataset (IEEE DataPort): https://ieee-dataport.org/comment/7075
- Sample agreement articles: https://nst.com.my/node/379903/amp , https://www.propertyguru.com.my/property-guides/exploring-tenant-rights-and-tenancy-agreement-in-malaysia-23640

## Still to check

- Obtain written redistribution/annotation permission for the UiTM residential form or a comparable English template.
- Re-check the Residential Tenancy Act status close to submission; the sources above are from mid-2026.

## Implications

- Malaysian data must come from permissioned templates, consented and anonymised private agreements, or team-written synthetic agreements (decision pending with the team leader).
- The absence of public annotated Malaysian tenancy data supports the project's research gap, stated cautiously: public annotated Malaysian tenancy resources are limited.
- Public availability is not the same as a redistribution licence. The project records the new Malaysian examples but does not commit or label them as reusable gold without written permission.
