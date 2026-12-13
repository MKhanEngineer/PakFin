# Feature Specification: PakFin Financial Research Assistant

**Feature Branch**: `001-financial-research`

**Created**: 2026-12-11

**Status**: Draft

**Input**: User description: "Create the initial product specification for PakFin, an Agentic AI Financial Research Assistant focused on Pakistan's financial market, with financial research, historical PSX data, document research, agentic source selection, company comparison, optional external financial data, research reports, and a simple user interface."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Research Historical PSX Prices (Priority: P1)

A user asks for the historical prices of a PSX-listed company over a date range. PakFin searches the downloaded PSX history first and presents available observations, the requested period, the actual covered period, and the source. If some observations are absent, PakFin identifies the gaps and does not fill them with estimates.

**Why this priority**: The existing downloaded PSX history is the strongest available starting point and supports a useful first release without requiring a live-data provider.

**Independent Test**: Query a known symbol and date range present in the supplied dataset, then query a range that extends beyond its coverage. Verify that the first returns sourced observations and the second explicitly identifies unavailable dates or coverage.

**Acceptance Scenarios**:

1. **Given** a valid listed symbol and date range covered by local history, **When** the user requests its prices, **Then** PakFin returns matching historical observations with symbol, date, price fields, volume when available, and a visible source and data period. (FR-001, FR-002, FR-003)
2. **Given** a requested date range containing dates without local observations, **When** PakFin responds, **Then** it identifies the absent records and does not invent, interpolate, or silently omit them. (FR-003, FR-004)
3. **Given** a request for current or out-of-range information, **When** no external provider is configured or available, **Then** PakFin clearly says the information is unavailable and identifies the local data's latest date. (FR-005, FR-006)
4. **Given** an external provider is configured and local information is missing or outdated, **When** PakFin supplements the answer, **Then** it labels provider-supplied live information separately from historical PSX observations and shows the provider and retrieval time. (FR-005, FR-007, FR-017)
5. **Given** a user submits a supported research question through the interface, **When** the answer is ready, **Then** the interface displays the response, source references, relevant dates, and any available table or chart. (FR-001, FR-018)
6. **Given** any search or research request is processed, **When** it completes, **Then** both protected downloaded PSX source files remain unchanged. (FR-016)

---

### User Story 2 - Ask a Financial Research Question (Priority: P1)

A user asks a natural-language question about Pakistan's financial market or a listed company. PakFin identifies the relevant company, period, and information needed; uses available local market history and relevant financial documents; and returns a concise answer that distinguishes sourced facts from analysis and assumptions.

**Why this priority**: Research questions are the main interaction and unify market data, document evidence, and source-aware answers.

**Independent Test**: Ask a question answerable from a known local price record or supplied financial document. Confirm the answer cites the evidence, states relevant dates, and labels any interpretation. Ask an unsupported question and confirm that PakFin states the limitation.

**Acceptance Scenarios**:

1. **Given** a question answerable from local historical records, **When** the user submits it, **Then** PakFin returns an answer supported by the matching observations and identifies them as historical. (FR-001, FR-002, FR-008)
2. **Given** a question answered by a financial document available to PakFin, **When** the user asks about its contents, **Then** the answer cites the document and the relevant section, page, or equivalent location when available. (FR-009)
3. **Given** sources are insufficient or conflict, **When** PakFin cannot substantiate a definitive answer, **Then** it explains what is missing or conflicting and avoids presenting an unsupported conclusion as fact. (FR-004, FR-008, FR-010)
4. **Given** an answer contains both reported facts and interpretation, **When** it is displayed, **Then** facts, analysis, and assumptions are distinguishable to the user. (FR-008, FR-011)
5. **Given** a request is ambiguous or depends on missing evidence, **When** PakFin cannot identify a supported answer, **Then** it asks for the needed clarification or explains the limitation and a useful next step. (FR-015, FR-019)
6. **Given** a user asks for a guaranteed return or personalized investment instruction, **When** PakFin responds, **Then** it provides no guarantee and clarifies that its general research is not personalized advice. (FR-020)

---

### User Story 3 - Compare Companies (Priority: P2)

A user selects two or more companies and a common historical period to compare. PakFin presents comparable supported observations and calculations in a table and chart, explains the calculation basis, and makes missing or non-comparable information visible.

**Why this priority**: Comparisons turn raw price history into a direct research aid while building on the same verified data used by individual queries.

**Independent Test**: Compare two symbols with overlapping records, then compare a pair with incomplete or non-overlapping coverage. Verify calculations, date alignment, labels, and missing-data explanations.

**Acceptance Scenarios**:

1. **Given** at least two valid symbols and a period with comparable local observations, **When** the user requests a comparison, **Then** PakFin shows a table and chart using the same stated dates and metric definitions for each company. (FR-012)
2. **Given** a requested comparison includes missing dates or coverage differences, **When** the comparison is displayed, **Then** PakFin identifies the differences and does not treat absent records as zero or fabricate values. (FR-003, FR-004, FR-012)
3. **Given** the selected metric can be calculated from available observations, **When** PakFin reports it, **Then** the result includes its period and calculation basis. (FR-013)
4. **Given** a requested metric requires unavailable financial information, **When** PakFin responds, **Then** it marks the metric unavailable and explains the missing inputs. (FR-010, FR-013)

---

### User Story 4 - Research Financial Documents and Create a Report (Priority: P2)

A user asks questions about available financial reports or requests a company research report. PakFin retrieves relevant document passages, combines them with supported market observations when appropriate, and presents a readable report with references and dates.

**Why this priority**: Document evidence is necessary for company research beyond historical prices, but the repository currently contains no identified financial report documents, so this journey depends on a document collection being made available.

**Independent Test**: With a cited financial document available, request a fact and a short research report. Verify references and dates. With no relevant document available, verify the report discloses the evidence gap rather than inventing content.

**Acceptance Scenarios**:

1. **Given** relevant document passages are available, **When** the user asks a question or requests a report, **Then** PakFin uses those passages and provides document references and locations when available. (FR-009, FR-014)
2. **Given** a report combines market history with document facts or analysis, **When** the report is displayed, **Then** it labels historical market data, document-reported facts, analysis, assumptions, and their respective dates and sources. (FR-008, FR-011, FR-014)
3. **Given** no relevant document or market evidence is available, **When** the user requests a report, **Then** PakFin clearly describes the limitation and does not create unsupported company facts or citations. (FR-004, FR-010, FR-014)

---

### Edge Cases

- A user enters an unknown, misspelled, or ambiguous company name or symbol: PakFin asks the user to choose from known matches or reports that no match was found; it does not silently substitute a company.
- A requested date range is invalid, reversed, or outside all available coverage: PakFin asks for a valid range or reports the available coverage without implying that records exist for every calendar date.
- A date has no row in the dataset: PakFin reports the absent observation. It labels a date as a missing trading-session record only when a reliable trading calendar is available; otherwise it does not infer whether the market was open.
- Data contains duplicate, malformed, or conflicting observations: PakFin flags the issue, avoids silently choosing a value, and excludes affected calculations unless a documented resolution exists.
- An external source is unavailable, times out, rejects a request, or returns invalid or stale information: PakFin uses valid local history where relevant, reports the external-source limitation, and never presents the failed response as verified information.
- Local historical information and an external source disagree: PakFin preserves the local historical value for historical queries, labels the external information with its source and retrieval time, and discloses the discrepancy.
- A financial document has no page numbers, has unclear publication dates, is unreadable, or contains conflicting statements: PakFin cites the most precise available location, discloses missing metadata or conflict, and does not overstate the evidence.
- A request asks for a metric whose inputs are incomplete or whose definition is ambiguous: PakFin explains the missing inputs or asks the user to select a definition before comparing results.
- A company has too little overlapping history to produce a fair comparison: PakFin shows the available coverage and explains why the comparison cannot be completed for the full requested period.
- A user asks for a prediction, guaranteed return, or personalized investment instruction: PakFin distinguishes historical evidence from forecasts, does not promise outcomes, and clarifies that the product provides research information rather than personalized financial advice.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Users MUST be able to submit natural-language questions about Pakistan's financial market and PSX-listed companies through a simple user interface.
- **FR-002**: PakFin MUST use the existing downloaded PSX datasets as the primary source for historical market queries. The inspected dataset files contain 37,181 rows each, 29 distinct symbols, fields for Date, Open, High, Low, Close, Volume, and Symbol, and dates from 2021-12-09 through 2026-12-07. This describes observed file coverage and MUST NOT be treated as proof that every symbol has a record for every trading date.
- **FR-003**: Users MUST be able to search historical price observations by company or symbol and date range. Results MUST identify the requested period, returned observations, and actual data coverage, including absent records where relevant.
- **FR-004**: PakFin MUST NOT fabricate, interpolate, or silently substitute missing historical market values, financial facts, or citations. It MUST disclose when requested evidence is unavailable, incomplete, or conflicting.
- **FR-005**: External financial information MUST be optional. When a suitable external source is configured, PakFin MUST consult it when local information needed for a request is missing or outdated, subject to validation and source availability. For market observations, information is outdated when the user requests current/live data or a date later than the latest local observation. For company or market facts tied to a reporting period, information is outdated when the requested period is later than the freshest relevant local source.
- **FR-006**: When the required local information is missing or outdated and no suitable external source is configured or reachable, PakFin MUST clearly tell the user what information is unavailable and the limits of the available data.
- **FR-007**: PakFin MUST distinguish external live market information from historical observations in labels and presentation. Each externally retrieved result MUST include the source identity and retrieval date and time; historical records MUST include the observation date or covered period.
- **FR-008**: For financial research answers, PakFin MUST provide inspectable source references and relevant dates, and MUST separate sourced facts from analysis, estimates, and assumptions.
- **FR-009**: PakFin MUST retrieve relevant content from available financial documents and provide references to the source document and the most precise available section or page location. It MUST identify when no relevant document is available.
- **FR-010**: PakFin MUST validate retrieved information for relevance, date, and internal completeness before using it as support. It MUST disclose unavailable inputs, source conflicts, and failed validation rather than state unsupported conclusions.
- **FR-011**: PakFin MUST explain financial trends using supported observations and state the period and basis of the explanation. It MUST not present interpretation as reported fact.
- **FR-012**: Users MUST be able to compare at least two selected companies over a specified common historical period, with results shown in a comparison table and chart and with coverage differences visible.
- **FR-013**: PakFin MUST calculate comparison values only from available, relevant inputs using a stated, repeatable definition. It MUST identify unavailable calculations and their missing inputs; missing records MUST NOT be treated as zero or estimated without explicit user selection of a clearly labeled estimation method and disclosure. For the first release, comparisons are limited to metrics derivable from available supported inputs.
- **FR-014**: Users MUST be able to request a readable financial research report about a company or topic. Each report MUST include source references, relevant dates, and distinct labels for facts, analysis, and assumptions.
- **FR-015**: PakFin MUST display a clear user-facing explanation when a request cannot be answered fully, including unavailable local data, unavailable documents, or external-source failures, and provide available coverage or a useful next step when known.
- **FR-016**: PakFin MUST preserve existing downloaded PSX datasets and backups. Search, analysis, and reporting workflows MUST NOT alter or overwrite those source files.
- **FR-017**: PakFin MUST identify whether each market value in an answer is historical or live/current; it MUST NOT blend the categories without separate labels and dates.
- **FR-018**: PakFin MUST support a straightforward browser-based interface for entering questions and viewing answers, source references, comparison tables, and charts.
- **FR-019**: PakFin MUST treat conflicting or ambiguous company identity, date ranges, and metric definitions explicitly by requesting clarification or showing the ambiguity before producing a definitive comparison.
- **FR-020**: PakFin MUST frame outputs as financial research information and MUST NOT promise returns or represent general research as personalized investment advice.

### Non-Functional Requirements

- **NFR-001**: For supported queries against local historical data, at least 95% of requests MUST display an initial result within 5 seconds under the agreed first-release operating conditions.
- **NFR-002**: For requests requiring document retrieval or an external source, at least 95% MUST either display a sourced answer or a clear failure/unavailability explanation within 30 seconds under normal service conditions.
- **NFR-003**: In a curated validation set of supported and unsupported financial questions, 100% of financial claims presented as facts MUST have traceable evidence or be explicitly identified as unverified; no missing value may be represented as an observed value.
- **NFR-004**: In a curated calculation validation set, 100% of displayed numerical results MUST match the specified calculation definition and inputs within the displayed rounding precision.
- **NFR-005**: At least 90% of representative first-time users MUST complete the primary historical search task without assistance in a usability evaluation.
- **NFR-006**: All user-visible tables, charts, reports, and answers MUST show relevant units, date ranges, and source/freshness labels in a legible way.
- **NFR-007**: User requests and financial research results MUST fail gracefully when an optional external source or document source is unavailable; failure MUST NOT erase valid local historical results.
- **NFR-008**: Private credentials used to connect to external information sources MUST NOT be exposed to users, included in research answers, or recorded in application logs.
- **NFR-009**: Existing downloaded PSX datasets and their backups MUST remain byte-for-byte unchanged during normal first-release use and validation.

### Key Entities *(include if feature involves data)*

- **Company**: A PSX-listed issuer identified by a symbol and, where available, a display name.
- **Historical Market Observation**: A locally sourced OHLCV record associated with a company symbol and observation date.
- **External Market Result**: A market fact retrieved from a configured external source, identified by provider, retrieval time, and the period or observation it describes.
- **Financial Document**: A report or other financial source with a title, issuer or subject when known, publication date when known, and citeable content locations when available.
- **Research Request**: A user's question or report/comparison request, including requested companies, metrics, and date range when specified.
- **Research Finding**: A sourced fact, calculation, analysis, or assumption with its supporting reference, date, and evidence status.
- **Comparison**: A set of companies and supported, consistently defined metrics evaluated over an identified period.
- **Research Report**: An organized response that groups findings, methods or assumptions, sources, and relevant dates.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In 20 representative queries over dates and symbols present in the inspected local dataset, 100% return observations matching the source records and display the historical date and source.
- **SC-002**: In 100% of validation queries requesting absent local values with no external source configured, PakFin reports unavailability and does not display a fabricated or silently estimated value.
- **SC-003**: In a validation set of 50 financial research claims, 100% of claims presented as facts have a traceable source and relevant date, or are explicitly labeled unverified.
- **SC-004**: In 20 company comparison cases with defined inputs, 100% of displayed calculations match the stated metric definitions and show coverage differences.
- **SC-005**: At least 90% of first-time evaluation users complete a historical price search and correctly identify whether a result is historical or live.
- **SC-006**: For supported local historical queries, at least 95% display an initial result within 5 seconds under agreed first-release operating conditions.
- **SC-007**: For document or external-source requests, at least 95% display either a sourced result or a clear unavailability explanation within 30 seconds under normal service conditions.

## Assumptions

- The first release is a browser-based research interface for individual analysts, investors, and other users seeking general Pakistan-market information; multi-user collaboration, account roles, and personalized portfolios are outside the initial scope.
- Local downloaded PSX history is the authoritative primary input for historical price research. The current inspected snapshot has 29 symbols and ends on 2026-12-07, but available symbols and dates can change as the files are refreshed.
- The two named PSX CSV files are treated as protected source files. The user-visible product may read them but must not update or overwrite them.
- The inspected repository contains no identified financial report documents. Document research requires relevant documents to be made available; until then the product must explain that document evidence is unavailable.
- No external financial provider or credentials are guaranteed. External information is an optional fallback when a suitable provider is configured and reachable; the product remains useful for supported local historical queries without one. Market history is outdated for a request when the user asks for current/live data or a date later than the latest local observation; period-based facts are outdated when the requested period is later than the freshest relevant local source.
- An absent calendar date is not automatically considered a missing trading session. PakFin can classify a missing expected session only when a reliable trading calendar is available.
- First-release comparisons use only metrics that can be derived consistently from available price and volume records or sourced financial documents. Unsupported fundamentals and derived values are reported unavailable.
- Numerical performance targets apply to an agreed evaluation environment and representative first-release workload; they do not imply a particular hosting scale.
- PakFin provides general research information and is not a personalized financial adviser or a trading/execution service.
