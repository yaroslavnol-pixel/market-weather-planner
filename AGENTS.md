<!-- LOVABLE:BEGIN -->
> [!IMPORTANT]
> This project is connected to [Lovable](https://lovable.dev). Avoid rewriting
> published git history — force pushing, or rebasing/amending/squashing commits
> that are already pushed — as it rewrites history on Lovable's side and the
> user will likely lose their project history.
>
> Commits you push to the connected branch sync back to Lovable and show up in
> the editor, so keep the branch in a working state.

## What Lovable manages

Rules outside this block are the project's own. Change the pieces below in
Lovable, not by hand. With the [Lovable MCP](https://mcp.lovable.dev)
connected, `send_message` asks Lovable to do it; otherwise ask the user to
use the editor.

- **Database.** Do not add or edit `supabase/migrations/` or `drizzle/`.
  Ask Lovable to change the schema.
- **Generated files.** Do not edit a file whose header says it is automatically
  generated.
- **AI gateway.** Keep model calls on Lovable's gateway, and keep
  `LOVABLE_API_KEY` out of browser code.
- **Connectors.** Lovable provides native connectors. `list_connectors` shows
  which are enabled; `add_connector` only returns the dashboard link. When a
  connector is enabled, calls go through the connector gateway and need
  `LOVABLE_API_KEY`. When Lovable does not provide one, users can bring their
  own key and store it in Secrets.
- **Secrets.** Lovable manages them. Do not put secret values in the repo.
<!-- LOVABLE:END -->

## Application architecture
- Keep the separately deployed Python FastAPI service authoritative for financial calculations and market retrieval; the Lovable runtime cannot execute this Python engine.
- Preserve target TanStack versions and bootstrap when importing source so hosting remains compatible.
- Render historical portfolio summaries only from validated backend responses; synthetic archive fixtures remain isolated from production views.
- Use semantic financial tokens and shared controls for all analytical views to maintain consistent states and formatting.
- Compare strategies through the backend snapshot endpoint with a common asset union and frozen clock to prevent mismatched source observations.
- Keep the realized-disposal tax estimate separate from mark-to-market historical and simulated results; its legal-year scope and limitations must remain explicit.
- Apply hypothetical asset and FX shocks in the Python service to verified post-close holdings, never in browser financial logic.
- Exclude Python bytecode, market cache and local environments from source control because they are disposable runtime output.
