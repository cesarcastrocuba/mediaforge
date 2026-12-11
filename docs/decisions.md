# Decisions

Owner decisions for MediaForge, numbered `MF-DEC-NNN`.

| ID | Status | Decision | Rationale |
| --- | --- | --- | --- |
| MF-DEC-001 | Approved | Owner decision 2026-12-11: the Owner created `mediaforge` (public) for the per-chapter videos of the handbooks. It starts with Phase 0, a skeleton that depends on no architecture choice: the CoreForge SDLC baseline in blocking mode, a Python CLI managed with uv with `doctor`, `status` and `release` on the `coreforge` package, and a documentation site built with CoreForge's generator and DesignForge's theme. CoreForge, DesignForge and DiagramForge are dependencies pinned by released commit, never copied; anything generic goes there. Each Phase 1 architecture point gets its own decision record, and nothing of it is implemented before the Owner decides it. | The skeleton is the same in every forge and can start at once; the architecture needs the Owner's choices and fresh licence checks first. |

## Recording a decision

1. Add the proposal in a pull request with context, alternatives and consequences.
2. Keep the status **Proposed** until the Owner confirms it.
3. Do not rewrite an approved decision; supersede it with a new row that references the old ID.
