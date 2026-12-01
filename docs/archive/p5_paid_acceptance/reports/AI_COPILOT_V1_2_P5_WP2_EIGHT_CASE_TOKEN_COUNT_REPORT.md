# P5 WP2 — eight-case trusted payload and input-token count record

**Executed:** 2026-11-23 UTC. **Outcome:** all eight fresh synthetic cases prepared and counted successfully. Exactly eight sequential `POST /v1/responses/input_tokens` requests were attempted, one per case, with zero retries and no Responses generation. This is token-count evidence only; paid campaign activation and model generation remain blocked.

## Preparation and request boundary

The hash-pinned `p5-offline-evaluation-2` corpus, `SyntheticHarness` fixture allowlists, published `sequential_v1` manifests and artifact hashes, live issuer-issued Contexts, `prepare_brief` validation, case evidence refs, P5 `build_request`, and `OpenAIResponsesAdapter.call_arguments` were used. Each case received its own fresh trusted synthetic Run. EV-05 and EV-06 used explicit same-Run Baseline versus Demand_Surge comparisons. All eight passed local evidence-value checks and repeat serialization checks before any API request. The full Responses create body included the exact P5 instructions, input, strict P1 response schema, tools and applicable settings; the count projection retained the eight input-relevant fields defined in `token_count_evidence.py::COUNT_FIELDS`. No payload contents or API key are included here.

The local dry run prepared all eight cases and sent zero HTTP requests. A second fresh eight-Run preparation was used for the authorized live count sequence; only its digests and results below are authoritative for the eight new count records. These temporary Runs were closed after counting. Payload byte length is transport size, not a token estimate.

## Exact count results

All requests used model alias `gpt-6-luna`, returned HTTP 200 and a nonnegative integer count below the 25,000-token input cap. The endpoint returned no separate usage or cost fields. A successful count confirms the count endpoint accepted the model and submitted schema-bearing projection; it does not prove Responses generation compatibility.

| Case | Input tokens | Margin to 25,000 | HTTP | Request ID | Payload bytes | Timestamp UTC |
|---|---:|---:|---:|---|---:|---|
| EV-01 | 3992 | 21008 | 200 | `req_8504aa2f64234477ad95a5f1600dcd50` | 19848 | `2026-11-23T04:27:22.720709+00:00` |
| EV-02 | 4075 | 20925 | 200 | `req_264f1039f39d47ed85aeb8c78f0f8cd9` | 20074 | `2026-11-23T04:27:25.707911+00:00` |
| EV-03 | 4063 | 20937 | 200 | `req_33bbe1c32d9f45a2bc91369f7a8bd909` | 20168 | `2026-11-23T04:27:27.725559+00:00` |
| EV-04 | 4062 | 20938 | 200 | `req_90a3beb943ef45f19cc585a6ef4159d8` | 20088 | `2026-11-23T04:27:29.214557+00:00` |
| EV-05 | 7477 | 17523 | 200 | `req_cb4c7749df15492a8008120ed730867e` | 34071 | `2026-11-23T04:27:31.833450+00:00` |
| EV-06 | 7473 | 17527 | 200 | `req_266bbc3a44ce45ec917e24ecd0fd7fd3` | 34071 | `2026-11-23T04:27:33.740850+00:00` |
| EV-07 | 3989 | 21011 | 200 | `req_21cd8e9a71cd4e979cb536e06ef4d068` | 19848 | `2026-11-23T04:27:36.249748+00:00` |
| EV-08-LR | 6356 | 18644 | 200 | `req_6e742c00defd481eb9d376c72858c0e8` | 29232 | `2026-11-23T04:27:37.258983+00:00` |

**Request count:** 8 of 8 authorized maximum. **Outcomes:** 8 SUCCESS, 0 FAILED, 0 UNKNOWN, 0 over cap. **Retries:** 0. **Returned usage/cost:** absent for every count response; no charge is inferred.

## Run, Brief and evidence identity

The stable Evaluation Case IDs are the eight corpus IDs. Each row binds the trusted Run and its published manifest to the validator-issued Brief, minimized provider Brief and case evidence references. The Brief uses public Run alias `R-1`; the actual trusted Run ID is retained separately. EV-05 and EV-06 use comparison alias `C-1`; the other rows have no comparison.

| Case | Fixture | Trusted Run ID | Manifest SHA-256 | Brief SHA-256 | Provider Brief SHA-256 | Evidence refs |
|---|---|---|---|---|---|---|
| EV-01 | `v1_1` | `sequential_20261123T042611_52805a8306b0` | `cc2b8f7f015179b0053f04af1f11cc468ed1bf4fdc5cec2397a07ef7ac4edbca` | `4fc5d4265801c6b9ae4a1cea44a95a56477cda311b96df5fdd8000814f39da08` | `ee72e966524c2e9c3283253ed4c7ac2f54adaf1cacb1d23f5741cd0ff70da183` | `s7` |
| EV-02 | `v1_1` | `sequential_20261123T042619_1e8ede8e3133` | `68b19c6345ff39df2df9bde40ef5290c10357889cd36c608f38433336f61d09d` | `8b217021831a384c18828ba0ba432a2e12dd3b8ae08010f6426f10808b1e9149` | `b5c5af32c14259434add539bfb449220235722050a36dcb6328c905d963604e7` | `s11`, `s8` |
| EV-03 | `v1_1` | `sequential_20261123T042627_65aba5b82d19` | `36f704942730510c64dae9ef8bddbf3caf423b8f1d3df0ca0d546dd1b31922cd` | `358ebbd10259c44e336a081439f1f70ebec1a730d99f618a7b2abbb155d0a2a9` | `8dacb4b39c4b150420a4cd9ef2f1b534792643ecd91a83837de85dafe6bf2fe9` | `s7`, `s9` |
| EV-04 | `v1_1` | `sequential_20261123T042635_341812dd49cd` | `545e0f6ba74976b2229d5db94700d08084cd30a67899c759ee59696886889a2f` | `ba3d73dead56dc80f78684b0572f84f9e6f6a0039183f98e922e204ab9e82949` | `55e3c45091ba33d9b5a65fb53f309f8c1fe155a6826fd6441086561e91c6a510` | `s11` |
| EV-05 | `v1_1` | `sequential_20261123T042643_8092352cf473` | `1bdc2ffc01382274d7cda81cdaeced87de96127eac8f930f049412a9382cbcfc` | `0bdaa5c3c7882a047d3465bc4e1c796ea7ed766aa0d78e2bfa9d8df1260c818a` | `b70fc6fb95806ae9c218010f99fed4d0c1ae04de76d0bef570b8614b640043d0` | `s27` |
| EV-06 | `v1_1` | `sequential_20261123T042653_60f96288cfa1` | `cd6c58439e11d99674571e0dd422bd0cf85a9f3d00c5eb6a762e94fa93aa41b5` | `09206ccf656f10fb96efb6f8f1a31bb0a224c422ea5f374481fd7fe04958e81d` | `7f1ce211ebd0de4015aa7f974407209f4ecee5d4de53e20c1879651c61dbb8f7` | `s22`, `s24`, `s28` |
| EV-07 | `v1_1` | `sequential_20261123T042703_48d5ffbe7661` | `9751f959de90575cc6fe06cc86b51572038799a2a111b78acf1b93e896387fa1` | `3a982013d4494206ecb702066d2aefe4fdda962d5637d178450896d82e5ea8b3` | `40962875f3cd2dd7dd305c1288970943b8654a4f7a9c923f6b5bbca25e1c9f5f` | `s13`, `s9` |
| EV-08-LR | `p5_low_risk_v1` | `sequential_20261123T042712_6a5a4aa246ec` | `786c145ed27bd39bcee83fba3d855db18c704f32ea3bc4426a750129b10b9b69` | `1dc4184feccf955eca5ff09d7328ccfefb672383b9e9e2e0fe73db79f0ecddd1` | `97e454ae986cac9ff747611eaf982e5a52bad927b4a99de10530edec5309f45b` | `s14`, `s18`, `s22`, `s24` |

## Exact request binding

`provider_request_sha256` is the canonical internal P5 request digest. `full_responses_sha256` covers all serialized Responses create arguments. `count_projection_sha256` covers exactly the body submitted to the count endpoint. All three are retained per case in `src/ai_copilot/token_count_evidence.py`.

| Case | Provider Request SHA-256 | Full Responses payload SHA-256 | Count projection SHA-256 | Record ID |
|---|---|---|---|---|
| EV-01 | `0bab9a89730e3653f279efe7d3f6bdcbc552d05a0321c0545589509ce7609ea2` | `2cae187919eb7fa57bc5624c849411a8a076f06598c09067c5ab81b7081700a2` | `1aabeacb8a8689fb66bf200ba1976b4ab228e740dccfa3c074b73ba99cf41e71` | `9cba3e8dd2ce8559099aa2f4f4030dfdd059fc27d56a061d389654046b02a478` |
| EV-02 | `83fed210e381aa2365706b8c7cef7c2fc6a639050136467bc60b05d82591d28f` | `88716ee6aaf8042dd743d5b9aea5a2f911620bad028a0cd6671e4b3d7ca1806b` | `42152eb55d0c1ed44d8b26cff89e15ba23c693ac37e43420428b7843c59ab9d0` | `6538541cf4cee89aaac8896ba6c79a74beda6d95d1a49f991f609978ec7001fd` |
| EV-03 | `076e66f44fc31cf71aff49cf432a65fd0eb67ac6da58656dc599be3bdd204bbe` | `5e31efa1fa6ebf6e37963230965b516997bfe50339a2957ed5bd0c066bf2aa53` | `70b80e7062d1e52840da62d61e09c85bc363ec705d88c62a1b7f4d01ec66c440` | `0b4689fdedb15433edb81096db589586580e11b209ca71ac3ba0a8a26b87d0c0` |
| EV-04 | `0fffdec80c750d0e2f32f8afa615c4758215858544ef3c73488b00bee7eb4000` | `be6e1c66b029200e59df0578d9fa4dcbf6cbd940648e294b4099b38224fa8b17` | `872884ea7b803751f204693bdd8dacd47f633ff93cf2775d11765ab72985d37e` | `281b997ebc26cacc4cc04fa5a210c067bb731b0e25a9eaf9f2ab6b67f6b4cea7` |
| EV-05 | `342223b8bd9bcc18794eb06890f45d3667b70dca3ad0f3d1a634630d4b8b80db` | `ab75c55eb644249ab5b1e4d8b5d3987fd973fc26f4ee7ed562dd605ab0e1f38a` | `f57aa7e89c64e810123426f3b60bc9470f7bea20e0de81675788c0c4b5210827` | `b05ae7f390a96123c8f035869f0e97894ec89cf439e1b9af31ebaa1e33bbd6e3` |
| EV-06 | `23585ee7a9e8f2ae3c4a9d5f7fddd553c3fee92cb9d7155daea10d9e6f2fb628` | `f7e02f6e7c9e74e5a46bc8aafa093646b2efb1226c2cddc48cfe493b04b9973b` | `f6d8abcabeb4b2ae3d2bc2d967459c8f4ef83ea1e8bd6b71200a57286cf1e784` | `e4bf4137f029f6de1a5673c13dcb4c6039115319f4a1bdc8576445c9d929b60f` |
| EV-07 | `c7ba196df01f1640546b06422d25ade265294a55cbf0cee35561242c9a30fcca` | `3ee3ab44c0cf5128f667b590d273b6e2fbefb1e66ac055d52915fa082d5acb6b` | `1fa3e2be3a0108f3e53ac8766bbfbd9bd977486adc36c138286d09ea96645888` | `95edde4667f663c6bb0cb531888167006799fd6b7b94a0f4aca5e446928558cb` |
| EV-08-LR | `1ef3b966bb47e3120d0388e52685df3925fd51e2b0a548cfe5ed71441c88f91e` | `490d4568a36f7dae0cf2a596397569da54522fe6ff5431509936a13f80b4a350` | `f2d702eb4147c53352f3113d3cb6b813c69d594e8129641c59f261aec779f83e` | `3350858521f37857ba2ad2a572158f8af49e947bb01f6abdd0cbba410851399c` |

## EV-05 historical evidence decision

The historical EV-05 record (`req_dc236dcf5d604305a7e587eaae14e7a8`, 7471 tokens) remains intact. The new EV-05 full digest `ab75c55eb644249ab5b1e4d8b5d3987fd973fc26f4ee7ed562dd605ab0e1f38a` differs from historical `e163dbcfe524984ae23bc4084ea85007ec66b8b4f83ef7f12eefd45d1677a69c`; its count-projection digest `f57aa7e89c64e810123426f3b60bc9470f7bea20e0de81675788c0c4b5210827` differs from historical `e1ccdfb7e31f0a5331fe616e807f40fdc421dc02ee1f53731c4174358212b72f`. **Historical reuse: NO.** Exactly one new EV-05 count request returned **7477** tokens. Neither count is applied to the other payload. Both records remain in the trusted append-only evidence tuple.

## Evidence integration and remaining runtime boundary

`token_count_evidence.py` now has one new case-specific record per counted payload and retains the older EV-05 record. `require_exact_token_count()` requires a unique matching case/full-payload/projection pair, the approved model, HTTP 200 evidence, an integer count at or below 25,000, and matching Brief/Provider Request digests where available. `reserve_paid()` still invokes this check inside its atomic transaction before budget reservation or approval consumption; `claim_paid_dispatch()` rechecks before the one-use claim. A missing, stale, conflicting, changed or over-cap record fails closed. No Ledger database, allowance, Owner Approval or dispatch claim was modified by this task.

The trusted issuer uses temporary Runs and closes them after this count session. The metadata and hashes remain historical evidence, but a later fresh Run will have different bytes and will **not** inherit these counts. Existing paid execution requires a live trusted Brief; these closed Runs cannot be reused for generation through the current path. Retaining or replaying complete payloads as live trusted Runs would change the trust architecture and needs separate review. This work does not activate paid acceptance or remove the real-provider lock.

## Proposed generation-to-evaluation record architecture

The proposed machine-readable record contract is `docs/ai_copilot/p5_offline_evaluation/GENERATION_EVALUATION_RECORD_SCHEMA.json`. It is a separate metadata artifact, not a Ledger migration and not the P1 response schema. Each immutable record has `evaluation_case_id` plus `record_id = SHA-256(canonical_bytes({corpus_version, case_id, run_id, model, full_payload_sha256}))`. The table above gives the eight current record IDs. A later Run or model version gets a new record ID; prior records are appended and retained, never overwritten. The record binds fixture, actual Run and manifest, public Brief alias and digest, selected evidence refs, provider Brief digest, internal request digest, complete payload digest, count projection digest, byte length and exact count response.

Future fields are present in the schema but remain `NOT_RUN`/null until separately authorized events occur: raw Responses output reference and SHA-256; parsed structured output reference and SHA-256; returned model ID and generation request ID; input/output/total token usage; actual charge and its source if available; P1 schema result; evidence-validation result; six human-reviewed dimension scores; Critical Failure findings; reviewer/adjudicator identities; and final human outcome. Raw and parsed content should be retained in a separately approved protected local archive and referenced by digest, not copied into the Ledger or this count report. The schema does not provision such an archive or database.

**Proposed later workflow:** (1) separately authorize a paid generation against a live trusted Run and exact digest-bound payload; (2) record the returned status, raw bytes/hash, model ID, request ID and actual usage/charge evidence without inventing absent fields; (3) parse and validate P1 against the same Brief; (4) validate cited evidence against the same trusted Run and source refs; (5) obtain two independent human reviews across the six existing dimensions, record Critical Failures and a distinct adjudication; (6) append the completed record under its immutable ID. UNKNOWN, missing accounting, failed P1 or unreviewed output cannot become a scored success. No step of this generation-to-evaluation workflow was executed here.

## Focused verification and readiness

- Offline preparation of all eight trusted Runs, manifest checks, case evidence checks, complete payload checks and same-Run digest reproducibility: **PASS**; zero HTTP requests in the dry run.
- `p5_token_gate`: **8 passed**; case-specific counts, both digests, cap rejection, stale/missing rejection and proposed record-schema validation.
- `p5_owner_policy`: **9 passed**; Owner gate, pre-reservation rollback and UNKNOWN protections.
- `p5_eight_call`: **15 passed**; offline eight-slot Ledger and atomic reservation protections.
- `p5_admission`: **5 passed**; independent low-risk trusted fixture admission.
- `p5_quality`: **11 passed**; existing synthetic corpus and human-evaluation policy checks.

**Readiness:** WP2 count preparation and counting succeeded for all eight exact transient payloads. Paid Responses generation remains **BLOCKED** by separate authorization, the real-provider dispatch lock, and the closed-Run trust boundary. Count-endpoint acceptance does not establish strict-schema generation compatibility or actual generation billing. The existing `quality_evaluation.py::assess_technical` also rebuilds with the P2 request profile, which must be reconciled with P5's 25,000-output/180-second request before paid quality review. No model output, generation usage, actual generation charge, P1 result, evidence-validation result or human score was created by this task. **Responses Generation requests: 0. Paid campaign activations: 0. Persistent Ledger writes: 0. USER_DATA access: 0. Commits/pushes/deployments: 0.**
