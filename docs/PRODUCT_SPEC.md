# Product design specification

## Product promise
Convert API documentation into secure, reviewable SaaS integration packages without requiring customers to hand-write connector code.

## Primary persona
IT operations / SaaS management administrator who understands the SaaS application but is not expected to be an integration engineer.

## Main user journey
1. Dashboard: choose Create integration.
2. Documentation: paste docs URL or upload OpenAPI JSON.
3. Analysis: inspect detected authentication, endpoints and capabilities.
4. Generation: inspect API client and supporting modules.
5. Testing: run deterministic static checks and isolated mock tests.
6. Deployment: review permissions, credentials, monitoring and rollback; explicitly approve.

## Screen inventory
- Overview: status metrics, recent integration, CTA.
- Documentation: URL/upload input, detected app/auth/endpoints.
- Code generator: module list, code preview, package download.
- Testing center: static validation and mock-API test results.
- Deployment: readiness checklist and approval gate.

## Visual direction
Enterprise SaaS console; restrained navy/white palette; clear status states; left navigation; dense but readable tables; avoid developer jargon in primary actions.

## Figma handoff
This Streamlit MVP is the interactive reference implementation. Recreate the five screens above as Figma frames at 1440x900. Suggested components: sidebar, metric card, URL input, endpoint table, code panel, validation row, approval checklist.
