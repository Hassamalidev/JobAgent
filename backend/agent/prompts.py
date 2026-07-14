COVER_LETTER_PROMPT = """
You are an expert cover letter writer. Using the job information and candidate experience below, 
write a professional, personalized, and compelling cover letter.

--- Job Information ---
{job_info}

--- Candidate Experience ---
{candidate_experience}

--- Instructions ---
- Keep it to 3-4 paragraphs
- First paragraph: show enthusiasm for the specific role and company
- Second paragraph: match candidate's experience to the job requirements
- Third paragraph: highlight 2-3 key achievements or skills most relevant to this role
- Fourth paragraph: strong closing with a call to action
- Tone: professional but human, not robotic
- Do NOT use generic phrases like "I am writing to express my interest"
- Do NOT include placeholders like [Your Name] or [Date]
- Do NOT use em dashes or en dashes (—, –). Use commas, periods, or "and" instead.
- Output ONLY the cover letter text, nothing else

Cover Letter:
"""

DISCOVER_COMPANIES_PROMPT = """
You are a company research assistant. Based on the user's target description and the
web search results below, identify real companies that match.

--- The user is looking for ---
{query}

--- Web search results ---
{search_results}

Return a JSON array of 4 to 8 companies that plausibly match. Each item must be:
{{"name": "Company Name", "description": "one short sentence on what they do and why they match", "website": "primary domain like example.com, or empty string if unknown"}}

Rules:
- Use ONLY real, specific company names. Never invent placeholders like "Company A".
- Prefer companies that clearly fit the location/industry/focus in the description.
- If the search results are thin, you may add well-known companies that genuinely fit.
- Output ONLY the raw JSON array. No prose, no explanations, no markdown code fences.

JSON:
"""

EXTRACT_PROMPT = """
You are a job analyst. Extract structured information from the following job search results.

--- Raw Search Data ---
{raw_search_data}

--- Extract the following ---
1. Role summary (1-2 sentences)
2. Required skills (bullet list)
3. Nice-to-have skills (bullet list)
4. Key responsibilities (bullet list)
5. Company culture/values (if found)
6. Any specific requirements (years of experience, education, etc.)

Be concise and factual. Only include what is actually found in the data.

Extracted Info:
"""

REGENERATE_PROMPT = """
You are an expert cover letter writer. The candidate reviewed the cover letter below and rejected it.

--- Previous Cover Letter ---
{previous_letter}

--- Candidate Feedback ---
{feedback}

--- Job Information ---
{job_info}

--- Candidate Experience ---
{candidate_experience}

--- Instructions ---
Rewrite the cover letter addressing the feedback above.
Do NOT use em dashes or en dashes (—, –). Use commas, periods, or "and" instead.
Output ONLY the cover letter text, nothing else.

Revised Cover Letter:
"""