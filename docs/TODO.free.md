# FreeLLMAPI todo list

Generated: 2026-12-02 01:54

> **Reconciliation (2026-12-02):** this is an advisory second-opinion plan, not
> the work list that was executed. The planner proposed a Docker/Firecracker
> audit pipeline, which is out of scope for a stdlib-only terminal/Termux tool
> whose CI already runs `unittest` on five Python versions. The concrete
> defects found by the self-audit and the model review are tracked, fixed and
> ticked in [`AUDIT_TODO.md`](AUDIT_TODO.md), with the end-to-end sandbox
> evidence in [`AUDIT.md`](AUDIT.md).

## Request (verbatim)

> never use the api keys i gave u to write code the all the other api keys is just auditors audit your code review after your work i qikk not tell every time this you have to automaticaly audit your code by yourself and the api keys all tge api keys also have u patched the bugs to prevent you have to always use the todo list skill like if u got bugs list and tick only you fixed and just rexhcks then audit code by yourself and by your all api keys and communicate other api keys and decide which api key is coreext after fixing the full tor our terminal app make a sandbox and check our termibal app from every angle like begin8ng stage downloading stage using our app every featyres checking app works use complex ways like every possible ways then deelete the sandbox after finding all thw bugs missing features problems in a list as a todo list and rechexs list if u missed anything then fix the terminal app and push to repo the fixed version

### Phase 1: Environment & Pipeline Setup

1. [ ] **Define Secure Repository and Orchestration Framework**
   * **Who it is for**: Devops and Pipeline Engineers.
   * **What "done" looks like**: A dedicated pipeline runner is provisioned with secure environment variable injection for multiple audit API keys, preventing unauthorized access or credential leakage.
   * **Dependencies**: None.
   * **Parallel Work**: Can be built in parallel with Step 2.

2. [ ] **Integrate Version Control Triggers and Workflows**
   * **Who it is for**: Release Engineers.
   * **What "done" looks like**: CI/CD pipeline triggers on every pull request or manual dispatch, executing a controller script that runs the entire test-audit-fix-cleanup flow.
   * **Dependencies**: None.
   * **Parallel Work**: Can be built in parallel with Step 1.

---

### Phase 2: Sandboxing & Run-Time Isolation

3. [ ] **Implement Ephemeral Containerized Sandbox**
   * **Who it is for**: Security Engineers and System Administrators.
   * **What "done" looks like**: A lightweight virtualized or containerized environment (e.g., Docker or Firecracker VM) is spun up dynamically to isolate the terminal app run execution from the host system.
   * **Dependencies**: Step 1.
   * **Parallel Work**: None.

4. [ ] **Automated Clean-Up and Tear-Down Action**
   * **Who it is for**: Platform Reliability Engineers.
   * **What "done" looks like**: An automated teardown script runs unconditionally in a post-execution block, completely purging the sandbox container, virtual disks, and temp files to guarantee zero state persistence.
   * **Dependencies**: Step 3.
   * **Parallel Work**: None.

---

### Phase 3: Multi-Agent Consensus & Audit Engine

5. [ ] **Design Multi-Key LLM Routing and Verification Agent**
   * **Who it is for**: AI and Automation Engineers.
   * **What "done" looks like**: An orchestration script queries multiple configured LLM API keys in parallel, acts as an aggregator to compare their outputs (audits), and uses a consensus algorithm to select the correct fix.
   * **Dependencies**: Step 1.
   * **Parallel Work**: Step 3 and Step 6 can be done in parallel.

6. [ ] **Parse Terminal App Dependency and Setup Flow**
   * **Who it is for**: Test Engineers.
   * **What "done" looks like**: An installation scanner crawls the repository, determines package requirements, executes the install process in the sandbox, and registers success or failure logs.
   * **Dependencies**: Step 3.
   * **Parallel Work**: Step 5.

---

### Phase 4: Dynamic Testing & Bug Extraction

7. [ ] **Simulate End-to-End Terminal Interaction (CLI Harness)**
   * **Who it is for**: QA Engineers and End Users.
   * **What "done" looks like**: A testing harness (e.g., using `pexpect` or similar terminal automation tools) inputs normal, boundary, and destructive CLI commands, tracking output responses and exit codes.
   * **Dependencies**: Step 6.
   * **Parallel Work**: None.

8. [ ] **Structure Defect Report and Checklist Generator**
   * **Who it is for**: Product Managers and Developers.
   * **What "done" looks like**: Errors, uncaught exceptions, and incorrect terminal outputs are captured, compiled into a structured markdown checklist (`todo.md`), and saved locally.
   * **Dependencies**: Step 7.
   * **Parallel Work**: None.

---

### Phase 5: Self-Healing & Verification Flow

9. [ ] **Automate Code Patching Routine**
   * **Who it is for**: Software Developers.
   * **What "done" looks like**: The consensus audit engine reads the defect checklist, generates codebase patches, modifies the local files inside the sandbox, and checks off each fixed item.
   * **Dependencies**: Step 5, Step 8.
   * **Parallel Work**: None.

10. [ ] **Re-run Regressive Sandboxed Tests**
    * **Who it is for**: Automation Engineers.
    * **What "done" looks like**: The dynamic terminal interaction engine executes a second round of verification against the updated code to ensure the issues in the checklist are resolved and no regressions are introduced.
    * **Dependencies**: Step 9.
    * **Parallel Work**: None.

---

### Phase 6: Push to Repository & Documentation

11. [ ] **Integrate Verified Push mechanism**
    * **Who it is for**: Release Managers.
    * **What "done" looks like**: On successful test pass, the script stages changes, commits them with an automated audit log, and pushes them back to the repository.
    * **Dependencies**: Step 10.
    * **Parallel Work**: None.

12. [ ] **Generate Run History and Audit Trail Documentation**
    * **Who it is for**: Auditors and Compliance Officers.
    * **What "done" looks like**: A markdown document is committed detailing the run time, test cases verified, API agent discussions/consensus outcomes, and resolved bugs.
    * **Dependencies**: Step 11.
    * **Parallel Work**: None.

---

### Risks, Unknowns, and Research Areas

* **Multi-API Consensus Stalemates**: What happens if the API agents disagree on a code fix? *Research is required to design a voting mechanism or tier system (e.g., Primary Agent vs. Reviewer Agent) to handle divergent agent responses.*
* **Sandbox Escape and Arbitrary Code Run**: If the terminal app evaluates external scripts, it could try to break isolation. *Research is required on configuring strict read-only/no-network permissions for the container during the audit phase.*
* **Infinite Auto-Fix Loops**: The agent might fix a bug, introduce another, and run in a continuous loop. *Implement a hard exit limit of 3 run cycles to prevent budget depletion on the API keys.*
