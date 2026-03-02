# AGENT PLAYBOOK FOR BIBLICAL MUSES

1. Purpose: equip autonomous agents with everything needed to build, lint, test, and extend this modern Vite + React + TypeScript starter while respecting existing conventions.
2. Scope: instructions apply to the entire repository; update this file whenever lint rules, scripts, or style guidance changes.
3. Cursor rules: none found in `.cursor/rules/` or `.cursorrules`; nothing special to import.
4. Copilot rules: `.github/copilot-instructions.md` is absent; no hidden constraints from GitHub Copilot.
5. Package manager: project ships with `package-lock.json`, so run npm commands (`npm install`, `npm run dev`, etc.) unless you deliberately migrate.
6. Node target: expects a reasonably current Node 18+ runtime to satisfy Vite and SWC requirements.
7. Module alias: `@` resolves to `src/` via `vite.config.ts`; leverage it for absolute imports.
8. Git hygiene: never rewrite or remove user changes; keep edits focused; do not commit unless explicitly requested.
9. Environment files: no `.env` required yet; if you add one, document variables here and guard secrets.
10. Default branch state: treat repo as greenfield but production-ready; keep CI-safety in mind even if CI is not wired up.

## CORE COMMANDS

11. Install deps: `npm install` (already executed, but rerun after dependency edits).
12. Start dev server: `npm run dev` (Vite dev server with hot module reload and React Fast Refresh).
13. Production build: `npm run build` (runs `tsc -b` for type-check, then `vite build`).
14. Preview production build locally: `npm run preview` (serves `dist` output from the previous build).
15. Lint entire repo: `npm run lint` (ESLint flat config with React hooks + Prettier integration).
16. Format code: `npm run format` (Prettier `--write .`).
17. Run unit tests once: `npm test` (Vitest `run` mode, no watch).
18. Watch tests during development: `npx vitest watch` (respects same config defined in `vite.config.ts`).
19. Generate coverage: `npx vitest run --coverage` (uses reporters `text` + `lcov` per config).
20. Check type errors quickly: `npx tsc --noEmit -p tsconfig.app.json` or rely on `npm run build` (already runs `tsc -b`).

## RUNNING SINGLE TESTS

21. Single file: `npx vitest run src/App.test.tsx` (fastest path; accepts glob patterns).
22. Single test name: `npx vitest run src/App.test.tsx -t "hello world"` (quotes required for spaces/case-insensitive matching).
23. Filter by suite: `npx vitest run -t App` (matches describe block names).
24. Watch single file: `npx vitest watch src/App.test.tsx` for TDD loops.
25. When using npm scripts, append `--` to pass args, e.g., `npm test -- src/App.test.tsx -t "hello world"`.
26. Tests run in `jsdom` with globals + Testing Library helpers configured via `src/setupTests.ts`.
27. Coverage excludes `src/main.tsx` by default; update `vite.config.ts` if additional files should be skipped.
28. Keep tests colocated under `src/`; follow `.test.tsx` naming for React components.
29. Extend `setupTests.ts` if you need additional matchers or mock servers; prefer modular imports to avoid polluting global scope.
30. Clean up timers/mocks within each test to keep Vitest deterministic.

## TOOLING SNAPSHOT

31. Build stack: Vite 5 + React 18 + SWC plugin for fast transforms.
32. Language level: TypeScript 5 strict mode with isolated modules and DOM libs enabled.
33. Entry point: `src/main.tsx` bootstraps `ReactDOM.createRoot` with `React.StrictMode`.
34. Tests: Vitest + @testing-library/react + jest-dom matchers preloaded.
35. Linting: ESLint 9 flat config layering `@eslint/js`, `typescript-eslint` recommended + stylistic sets, React Hooks plugin, React Refresh plugin, Prettier last to disable conflicting style rules.
36. Formatting: Prettier config enforces `semi: true`, `singleQuote: true`, `trailingComma: 'all'`, `printWidth: 100`, `tabWidth: 4`.
37. Type configs: `tsconfig.app.json` for browser code, `tsconfig.node.json` for tooling; project references defined in root `tsconfig.json`.
38. Assets: plain CSS (`src/index.css`, `src/App.css`) and static SVGs in `src/assets`.
39. Module alias: `@` → `src` for JS/TS; configure IDE path mapping accordingly.
40. Browser support: default Vite target (ES2019+) unless customized later.

## CODE STYLE: GENERAL PRINCIPLES

41. Prefer TypeScript interfaces/types over raw JS; avoid `any`. If unavoidable, wrap in TODO with owner + rationale.
42. Keep components as functions; no legacy class components.
43. Use hooks thoughtfully; obey ESLint `react-hooks/rules-of-hooks` and `react-hooks/exhaustive-deps` warnings.
44. Co-locate component-specific styles, but keep shared tokens in `src/index.css` until a design system emerges.
45. Keep `src/App.tsx` minimal unless intentionally building showcase UI; `App` currently renders a simple Hello World stub.
46. Document exported utilities with concise comments only when behavior is non-obvious.
47. Use named exports for multi-function modules; default exports acceptable for React components that mirror file names.
48. Keep functions pure when possible; isolate side effects (fetching, localStorage) in dedicated hooks/services.
49. Normalize data at boundaries; avoid passing raw API responses deep into components.
50. Favor composition over inheritance; break UI into small testable components.

## TYPE SYSTEM PRACTICES

71. Enable strict mode (already on) and keep it that way; do not disable `strict` flags globally.
72. Prefer explicit return types for exported functions and hooks.
73. Use discriminated unions for variant props rather than boolean flags when modeling complex states.
74. For component props, define an interface directly above the component or in a `types.ts` when shared.
75. Narrow `unknown` before use; never cast blindly unless interacting with third-party APIs and include a comment.
76. When dealing with DOM elements, use specific event/element types from React (e.g., `React.MouseEvent<HTMLButtonElement>`).
77. Keep `tsconfig.app.json` and `tsconfig.node.json` aligned when adding compiler options.
78. If you introduce path aliases, update both tsconfigs and ESLint parser options.
79. Remember `noEmit` is true, so `tsc` acts as a type checker only; build output comes from Vite.
80. For JSON imports, rely on `resolveJsonModule: true`; ensure types exist or shape the parsed data manually.

## REACT CONVENTIONS

81. Wrap root render in `React.StrictMode` (already done) and keep it unless profiling shows issues.
82. Use functional components with hooks; avoid direct DOM manipulation unless refs make it unavoidable.
83. Manage state with `useState`, `useReducer`, or context when necessary; no state library is configured yet.
84. Derive memoized values via `useMemo` when expensive calculations would trigger re-renders; lint ensures dependencies are listed.
85. For imperative handles, use `useImperativeHandle` sparingly and document why.
86. Keep accessibility in mind: label interactive elements, provide alt text for images, and use semantic HTML tags.
87. Keep component files focused; extract helper components rather than nesting large JSX blocks.
88. Do not leave unused buttons or placeholder actions in production builds; remove or stub responsibly.
89. Keep CSS imports minimal; adopt CSS modules or another system later if needed.
90. Tests should assert meaningful behavior (text, ARIA roles) using Testing Library best practices.

## TESTING PHILOSOPHY

111. Prioritize behavior over implementation details: test what the user sees.
112. Use Testing Library queries by role/label before resorting to text selectors.
113. Keep tests deterministic; mock time/network where necessary.
114. Group related assertions inside a single `it` block instead of duplicating test setup.
115. Name tests descriptively (`"shows hello world message"`, etc.).
116. Avoid snapshot tests unless the markup is extremely stable.
117. Clean up after mocking modules via `vi.resetModules()` or `vi.clearAllMocks()`.
118. Use `screen` queries for readability; avoid destructuring from render unless necessary.
119. Ensure coverage stays meaningful; add tests when editing core flows.
120. Extend `setupTests.ts` for shared mocks (e.g., ResizeObserver) if future features require them.
