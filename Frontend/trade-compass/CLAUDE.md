# Frontend Conventions

This file covers React/TypeScript conventions for trade-compass. See the root `CLAUDE.md` for project-wide rules.

## Components

- Use shadcn/ui components from `src/components/ui/`. Do not create custom UI primitives.
- Trading-specific components go in `src/components/trading/`.
- Functional components with hooks only. No class components.
- Add `data-testid` attributes to all interactive elements (buttons, inputs, selects).

## Data Fetching

- Use TanStack Query (`@tanstack/react-query`) for server state.
- Use `authFetch` from `@/lib/authFetch` for all authenticated API calls:

```typescript
const response = await authFetch(`/endpoint`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(params),
});
```

- Custom hooks go in `src/hooks/`. Follow existing `useMutation`/`useQuery` patterns.

## Types

- Define shared types in `src/types/`.
- Import with `@/` path alias (e.g., `import type { BacktestResult } from "@/types/trading"`).

## Styling

- Tailwind CSS utility classes only. No inline `style` props.
- Follow existing dark theme conventions.

## Formatting

- `src/components/ui/` is excluded from Prettier (shadcn generated code).
- Do not override `.prettierrc` settings in individual files.

## Auth

- Supabase auth via `@/lib/supabase`.
- Protected routes use `ProtectedRoute` component.
- User state managed in `src/contexts/AuthContext`.

## Logging

- Use `logger` from `@/lib/logger`. Never `console.log()` in app logic.

## Component Size Limits

- Components over 300 lines → split into sub-components in the same directory.
- Hooks over 200 lines → split by concern into separate hooks.
- Known violations to address: `TradingChart.tsx` (2406 lines), `Index.tsx` (1562 lines), `StrategyLab.tsx` (1142 lines).
