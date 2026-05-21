#!/usr/bin/env bash
# Loads two synthetic earnings call transcripts for ticker XYZ into the local API.
# Q3 2025: softer demand, margin pressure, customer concentration concern
# Q4 2025: stronger enterprise demand, improved margins, supply constraints, optimistic tone
#
# Usage: ./scripts/load_synthetic.sh [BASE_URL]
# Default BASE_URL: http://localhost:8000

set -euo pipefail

BASE_URL="${1:-http://localhost:8000}"

echo ">>> Loading synthetic transcripts into $BASE_URL ..."

# ─── Q3 2025 ──────────────────────────────────────────────────────────────────
echo ""
echo ">>> Ingesting XYZ Q3 2025..."

curl -s -X POST "$BASE_URL/ingest/local" \
  -H "Content-Type: application/json" \
  -d '{
  "symbol": "XYZ",
  "company_name": "Example Corp",
  "fiscal_year": 2025,
  "fiscal_quarter": 3,
  "source": "local",
  "transcript_text": "OPERATOR: Good afternoon and welcome to Example Corp Q3 2025 Earnings Call. I will now turn the call over to the CEO.\n\nCEO SARAH CHEN: Thank you. Good afternoon, everyone. I am Sarah Chen, CEO of Example Corp. I want to start by acknowledging that Q3 was a more challenging quarter than we had anticipated. Demand across our core mid-market segment softened noticeably as customers delayed purchasing decisions, citing macroeconomic uncertainty and tighter IT budgets. We observed elongated sales cycles throughout the quarter, particularly in the second half of September, and several large deals slipped into Q4 or beyond. Our pipeline remains healthy at face value, but conversion rates declined compared to historical norms.\n\nOn the margin front, we faced meaningful headwinds. Gross margins contracted approximately 180 basis points year over year, driven by a combination of higher cloud infrastructure costs and a shift in product mix toward lower-margin professional services engagements. We invested ahead of demand in our support organization, and while we believe these investments position us well for the long term, they pressured near-term margins. We expect to see these costs normalize over the next two quarters.\n\nOne area of concern I want to be transparent about is our customer concentration. Our top five customers represented 38 percent of revenue in Q3, up from 31 percent a year ago. While we value these strategic relationships deeply, we recognize this concentration increases our revenue variability and we are actively investing in expanding our mid-market and commercial customer base to reduce this dependency.\n\nCFO DAVID PARK: Thank you, Sarah. Total revenue for Q3 came in at $142 million, up 8 percent year over year but below our guidance range of $148 to $152 million. The shortfall was driven primarily by the demand softness Sarah described. Subscription revenue grew 14 percent, which is healthy, but professional services declined 6 percent reflecting project delays from our largest customers.\n\nGross margin was 61.2 percent, down from 63.0 percent in Q3 of last year. Operating expenses increased 18 percent as we continued to invest in go-to-market expansion and R&D. As a result, adjusted operating income was $11 million, representing a 7.7 percent adjusted operating margin, compared to 12.4 percent in the prior year period.\n\nWe ended the quarter with $318 million in cash and no debt. Free cash flow was $8 million, below the prior year level of $19 million, reflecting the higher operating expenditures.\n\nFor Q4, we are guiding to revenue of $148 to $155 million and adjusted operating margin of 8 to 10 percent. For the full year, we are updating our guidance to $566 to $573 million in revenue.\n\nANALYST QUESTION 1: Can you talk about the demand environment heading into Q4? Are you seeing any signs of recovery?\n\nCEO SARAH CHEN: That is a fair question. We are cautiously optimistic. We have seen some improvement in early Q4 deal activity, but it is too early to declare a definitive trend. Enterprise deals appear to be moving faster than mid-market. We believe some of the Q3 slippage will convert, but we are being disciplined in our guidance assumptions and not assuming a dramatic acceleration.\n\nANALYST QUESTION 2: On customer concentration, what is the timeline to reduce that dependency?\n\nCFO DAVID PARK: We are targeting to reduce our top five customer concentration to below 30 percent within six to eight quarters. We are expanding our inside sales team and increasing investment in digital demand generation. It is a multi-quarter effort and we are not satisfied with the current concentration level.\n\nANALYST QUESTION 3: Can you discuss gross margin trajectory? Do you expect it to recover?\n\nCEO SARAH CHEN: Yes. The primary drivers of margin pressure are infrastructure costs and professional services mix. We are executing a cloud cost optimization initiative that we expect to contribute 50 to 80 basis points of gross margin improvement over the next two to three quarters. In professional services, we are pricing more disciplined on new engagements and being selective about which projects we take on. We do expect gross margins to recover toward the 63 to 64 percent range over the next several quarters, assuming demand normalizes.\n\nOPERATOR: Thank you for joining Example Corp Q3 2025 earnings call."
}' | python3 -m json.tool

# ─── Q4 2025 ──────────────────────────────────────────────────────────────────
echo ""
echo ">>> Ingesting XYZ Q4 2025..."

curl -s -X POST "$BASE_URL/ingest/local" \
  -H "Content-Type: application/json" \
  -d '{
  "symbol": "XYZ",
  "company_name": "Example Corp",
  "fiscal_year": 2025,
  "fiscal_quarter": 4,
  "source": "local",
  "transcript_text": "OPERATOR: Good afternoon and welcome to Example Corp Q4 2025 and Full Year Earnings Call. I will now turn the call over to the CEO.\n\nCEO SARAH CHEN: Thank you. Good afternoon, everyone. I am delighted to report a strong Q4 that came in ahead of our expectations across most key metrics. Enterprise demand accelerated meaningfully during the quarter, with deal volumes up 27 percent year over year and average contract values expanding as customers made broader platform commitments. The demand softness we experienced in Q3 proved to be transient, and we exited the year with strong momentum. Our win rates improved in competitive situations and we closed several significant expansion deals with existing enterprise accounts.\n\nOn margins, we are pleased to report a meaningful recovery. Gross margins expanded to 64.8 percent in Q4, compared to 61.2 percent in Q3 and 63.0 percent in Q4 of the prior year. This improvement reflects the benefits of our cloud cost optimization work, better professional services discipline, and favorable product mix as subscription revenue outpaced services growth. We expect gross margins to remain in the 64 to 66 percent range for the foreseeable future.\n\nOne area I want to flag is supply constraints in our hardware-attached product line. We experienced component shortages that pushed approximately $9 million of hardware revenue out of Q4. We have secured additional supply agreements and believe this headwind will be largely resolved by the end of Q1 2026. This was an isolated issue and does not reflect overall demand conditions.\n\nLooking ahead, we enter 2026 with a record pipeline and strong enterprise bookings momentum. We are seeing increasing interest from Global 2000 accounts and our international expansion, particularly in Europe, is tracking ahead of plan.\n\nCFO DAVID PARK: Thank you, Sarah. Q4 revenue was $168 million, up 18 percent year over year and above our guidance range of $148 to $155 million. Subscription revenue grew 24 percent, and even professional services returned to growth at 7 percent. For the full year, revenue was $734 million, up 13 percent.\n\nGross margin in Q4 was 64.8 percent, a 360 basis point sequential improvement from Q3. Operating expenses grew only 9 percent in Q4 as we achieved leverage on our go-to-market investments. Adjusted operating income was $29 million, representing a 17.3 percent adjusted operating margin, our highest quarterly margin in two years.\n\nFree cash flow was $34 million in Q4, and for the full year, free cash flow was $71 million. We ended the year with $401 million in cash, a $83 million increase from the prior year, reflecting strong cash generation and disciplined capital allocation.\n\nFor Q1 2026, we are guiding to revenue of $170 to $178 million and adjusted operating margin of 15 to 17 percent. For full year 2026, we expect revenue of $730 to $760 million and adjusted operating margin of 16 to 18 percent.\n\nRegarding customer concentration, we made progress in Q4. Our top five customers declined to 33 percent of revenue from 38 percent in Q3, reflecting both the strong growth in our commercial segment and our active diversification efforts. We remain committed to reducing this below 30 percent.\n\nANALYST QUESTION 1: The margin improvement was impressive. How much is structural versus one-time?\n\nCEO SARAH CHEN: The improvement is predominantly structural. The cloud cost optimization work I described earlier is delivering durable savings. We also implemented new pricing guardrails on professional services contracts beginning in Q3, and those are now flowing through. Mix shift toward higher-margin subscription products is also a sustainable tailwind. We feel good about the 64 to 66 percent gross margin range as our new baseline.\n\nANALYST QUESTION 2: Can you quantify the supply constraint impact and your confidence in resolution?\n\nCFO DAVID PARK: The supply issue affected approximately $9 million of hardware-attached revenue in Q4. We have now secured multi-quarter supply commitments from two alternative vendors, and we have sufficient inventory visibility through Q2 2026. The issue was concentrated in one component category and is not indicative of broader supply chain stress.\n\nANALYST QUESTION 3: How is the competitive environment evolving? Are you seeing pricing pressure?\n\nCEO SARAH CHEN: We are seeing rational competitive behavior in the enterprise segment, where differentiation and platform depth matter more than price. In mid-market, there is some pricing pressure from newer entrants. However, our net revenue retention was 118 percent in Q4, up from 112 percent a year ago, which we believe reflects the strength of our value proposition and customer relationships. We are not chasing unprofitable deals to protect win rates.\n\nANALYST QUESTION 4: How should we think about the international expansion investment in 2026?\n\nCEO SARAH CHEN: Europe is our primary focus. We added a regional sales leader in the UK and are building local go-to-market capabilities in Germany and France. We expect international revenue to grow from roughly 14 percent of total revenue today to 20 to 22 percent within two years. The investment will be gradual and we do not expect it to be a meaningful headwind to operating margins in 2026.\n\nOPERATOR: Thank you for joining Example Corp Q4 2025 earnings call. Have a good evening."
}' | python3 -m json.tool

echo ""
echo "=== Synthetic data loaded successfully! ==="
echo ""
echo "Try these commands:"
echo ""
echo "  # Ask a question:"
echo "  curl -s -X POST $BASE_URL/ask \\"
echo "    -H 'Content-Type: application/json' \\"
echo "    -d '{\"symbol\": \"XYZ\", \"question\": \"What changed in demand and margin commentary?\", \"top_k\": 8}' \\"
echo "    | python3 -m json.tool"
echo ""
echo "  # Generate a change report (Q4 vs Q3):"
echo "  curl -s -X POST $BASE_URL/reports/change \\"
echo "    -H 'Content-Type: application/json' \\"
echo "    -d '{\"symbol\": \"XYZ\", \"fiscal_year\": 2025, \"fiscal_quarter\": 4}' \\"
echo "    | python3 -m json.tool"
