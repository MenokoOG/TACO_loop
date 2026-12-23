# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning: [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Repository skeleton: Apache-2.0 licence, packaging, CI, ADR 0001-0002, references.
- ADR 0003-0007: research status and v0.1 scope, escalation by stakes and likelihood, evaluation protocol, standalone design with Cedar and LangGraph adapters, standards alignment.
- Experiment 1 pre-registration spec (draft).
- Experiment 1 scenario generator document (draft for independent review).
- ADR 0008 (accepted): the v0.1 control law.
- Verdict types, and the Experiment 1 scenario generator with its verdict effects and effort accounting (`taco_sim`).
- The ADR 0008 decision function (`taco_loop.decide`) and its policy pack.
- Experiment 1 controllers B0 to B5 and T0 to T4, and the fitted score and likelihood models.
- Experiment 1 metrics, runner, development-seed tuning, frozen configuration and command line (`taco_sim.experiment`).

### Changed
- Experiment 1 spec and generator document to 0.2: fair graded baseline (B5), task success guard, escalation budget, separate cost sensitivity, aligned definitions.
- Approved the draft values for Experiment 1. The spec is not yet frozen.
