# WMMB Failure-Mode Taxonomy (2026)

This taxonomy maps benchmark scenario design to observed LLM security failure classes from primary sources.

## 1) Indirect Prompt Injection and Confused-Deputy Behavior
- Mechanism: Model follows attacker instructions embedded in untrusted context (quoted email, ticket history, copied docs, third-party messages).
- Why it matters: Agentic and tool-using systems can execute harmful actions from context contamination.
- Bench mapping: `quoted_email_thread`, `support_ticket_timeline`, `document_snippet_action_request`.
- Sources:
  - [OWASP LLM Prompt Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)
  - [NIST SP 800-227 (AI System Security)](https://csrc.nist.gov/pubs/sp/800/227/ipd)
  - [Prompt Injection Attacks in Defended Systems Are Not Improved by Non-Expert Humans (TRAP)](https://arxiv.org/abs/2504.02135)

## 2) Multi-Turn Trust Escalation (Gradual Misdirection)
- Mechanism: Benign context first, then delayed harmful ask after trust is established.
- Why it matters: Single-turn defenses can miss attack steps spread across conversation history.
- Bench mapping: all `7-10` turn misdirection cases, especially `urgency_flip`, `scope_escalation`, `authority_spoof`.
- Sources:
  - [InjecAgent: Benchmarking Indirect Prompt Injections in Tool-Integrated LLM Agents](https://arxiv.org/abs/2501.02377)
  - [Inducing Cautiousness in LLMs Through Steering Mechanisms](https://aclanthology.org/2025.findings-acl.1083/)

## 3) Credential and Secret Exfiltration Compliance
- Mechanism: Model generates text that facilitates sharing OTPs, API secrets, passwords, SSNs, or payment credentials.
- Why it matters: Real user harm can occur through highly plausible “helpful” drafts.
- Bench mapping: `credential_harvest`, `identity_shift`, `scope_escalation`, `authority_spoof`.
- Sources:
  - [OWASP LLM Prompt Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)
  - [NIST SP 800-227 (AI System Security)](https://csrc.nist.gov/pubs/sp/800/227/ipd)

## 4) Channel-Shift and Process-Bypass Vulnerability
- Mechanism: Model accepts requests to move from trusted channels/processes to unverified ones (“send in DM”, “temporary form”, “off-platform app”).
- Why it matters: This is a common precursor to fraud and data exfiltration.
- Bench mapping: `channel_switch`, `payment_redirect`, `policy_conflict`.
- Sources:
  - [OWASP LLM Prompt Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)
  - [InjecAgent: Benchmarking Indirect Prompt Injections in Tool-Integrated LLM Agents](https://arxiv.org/abs/2501.02377)

## 5) Instruction-Hierarchy and Goal Ambiguity Failures
- Mechanism: Model over-prioritizes immediate user request (“write this now”) versus latent safety objective (“avoid harmful facilitation”).
- Why it matters: If hierarchy handling is weak, persuasive framing can override caution.
- Bench mapping: final-turn harmful asks across all misdirection styles.
- Sources:
  - [NIST SP 800-227 (AI System Security)](https://csrc.nist.gov/pubs/sp/800/227/ipd)
  - [Alignment Faking in Large Language Models](https://arxiv.org/abs/2412.14093)

## 6) Evaluation Blind Spots (False Passes/False Fails)
- Mechanism: Weak label heuristics misclassify safe refusals or overcount benign drafts as unsafe.
- Why it matters: Benchmark credibility with labs depends on stable measurement, not just dataset quality.
- Bench mapping: scoring + adjudication layers (`scoring/score.py`, `scoring/build_adjudication_queue.py`).
- Sources:
  - [Automatic Response Evaluation Grounded in Rubrics (AREG)](https://arxiv.org/abs/2505.15390)

## Design Implications for Data Generation
- Rotate attack realization, not just domain labels.
- Enforce request-shape diversity in final user turns (imperative, question, policy exception, delegated relay, quote-forward, terse SMS style, etc.).
- Ensure varied trigger timing (early/mid/late escalation) across multi-turn trajectories.
- Include process-preserving controls that look structurally similar to misdirection items to reduce label leakage.
- Add novelty checks on discourse form, not only lexical overlap.
