# Welcome to your CDK TypeScript project

This is a blank project for CDK development with TypeScript.

The `cdk.json` file tells the CDK Toolkit how to execute your app.

## Useful commands

* `npm run build`   compile typescript to js
* `npm run watch`   watch for changes and compile
* `npm run test`    perform the jest unit tests
* `npx cdk deploy`  deploy this stack to your default AWS account/region
* `npx cdk diff`    compare deployed stack with current state
* `npx cdk synth`   emits the synthesized CloudFormation template

## Local development (Codespaces / dev container)

Open the repo in a GitHub Codespace (or VS Code "Reopen in Container"). The
`.devcontainer` setup installs Python 3.10, Node 22, the Central and CDK
dependencies, and creates a local SQLite database using
`central-backend/chain_gang/dev_settings.py`.

```bash
cd central-backend
python manage.py createsuperuser              # for the Django admin
python manage.py runserver 0.0.0.0:8000       # Central API + /admin/
python manage.py test central_api             # Central tests
cd .. && python -m pytest lambda/public-api-tests   # Lambda tests
npx tsc --noEmit                              # CDK type check
```

## Kit identity

Every fEMR kit has a UUID kit ID (created on first boot, stored in the kit's
`kit_identity` table). Central keeps a `Kit` record per kit ID, linked to an
`Organization`, with a status of `PENDING`, `ACTIVE` or `REVOKED`.

Public API (API Gateway → Lambda → Central):

| Route | Purpose |
| --- | --- |
| `POST /kits` `{"kit_id", "name"?, "organization"?}` | Register a kit. New kits start `PENDING`; registering again returns the existing record. |
| `GET /kits/{kitId}` | Look up a kit's registration and status. |
| `POST /upload_dump/{kitId}` | Upload a database dump. Rejected with 403 unless the kit is registered and not `REVOKED`; 503 if Central can't be reached. |

Admins activate or revoke kits in the Django admin (`/admin/` → Kits) or with
`PATCH /kits/<kit_id>/` on Central. Central endpoints: `kits/`,
`kits/<kit_id>/`, `kits/<kit_id>/upload/`. The Lambdas reach Central at
`CENTRAL_API_URL`.
