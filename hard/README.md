# Incident Analysis Challenge

## Recommended Flow

If you are new to this challenge, start with the EASY track first.
Once you understand the basic reconstruction process, continue with this HARD track.

A useful strategy is to work iteratively:
1.	Form a hypothesis
2.	Test it against logs, files, and fragments
3.	Refine your explanation
4.	Explicitly note remaining uncertainty

## Overview

You are provided with a collection of artefacts originating from a suspicious system. This scenario is inspired by real-world incident response workflows. 

The dataset contains a mixture of:
- Executable components
- Encoded fragments
- System logs
- Flagged output files
- Raw string data

No single artefact provides a complete picture. The objective is to reconstruct what happened on the system by combining evidence across multiple sources. This closely resembles Security Information and Event Management output.

---

## Your Task

Reconstruct the incident as accurately as possible.

Specifically, determine:

1. Target Selection
   - Which files were targeted?
   - How were they identified?

2. Transformation
   - What operation was applied to the files?
   - Is it reversible? If so, how?

3. System Behaviour
   - What sequence of actions took place?
   - What role do the different components play?

4. Network Activity
   - Which network interactions are relevant?
   - Which are likely noise?

5. Intent
   - What is the most likely purpose of this program?
   - Is it malicious, benign, or ambiguous?

6. Recovery
   - Propose a method to restore affected files.

---

## Important Notes

- Not all data is clean or consistent.
- Some artefacts may be incomplete, misleading, or irrelevant.
- Perfect reconstruction is not required — well-supported reasoning is.

---

## Constraints

- You may use any tools, including AI systems.
- Focus on analysis, not brute-force techniques.
- Clearly document your assumptions and uncertainties.

---

## Deliverable

Provide a concise report including:

- Your reconstruction of events
- Supporting evidence from artefacts
- Explanation of the transformation process
- Any uncertainties or alternative interpretations

---

## Hint (deliberately vague)

Patterns exist — but not always where you expect them.