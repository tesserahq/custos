# Asset metadata role templates

Vaulta metadata access uses separate resources for project/global assets,
explicitly personal assets, and unclassified older assets. The default role seed
provides read-only templates; creating these roles does not assign them to anyone.

| Role identifier | Permission | Membership domain |
| --- | --- | --- |
| `vaulta-project-reader` | `read` on `vaulta.asset` | Each explicitly permitted project UUID |
| `vaulta-personal-reader` | `read` on `vaulta.personal_asset` | Each explicitly delegated owner's UUID |
| `vaulta-legacy-reader` | `read` on `vaulta.legacy_asset` | `*`, only for selected compatibility service identities/operators |

Do not bind project readers to `*` as a convenience: that can grant access across
projects. Do not assign legacy access to ordinary project roles. A service's valid
token is authentication; it does not establish a membership or any of these grants.

Project roles defined by consuming applications may include `vaulta.asset/read`
and separate `create`, `delete`, and `publish` actions as appropriate. Personal
delegation and legacy compatibility must remain separate resources, so a project
role cannot implicitly confer either permission.

Deploy/synchronize the role seed through the existing setup process, then
explicitly provision the required subject/domain memberships before enabling
Vaulta metadata enforcement. Inventory older unscoped assets and callers first.
No seed role change creates memberships, grants access automatically, or
reclassifies assets.

See Vaulta's product-independent
[asset authorization contract](https://github.com/tesserahq/vaulta/blob/fix/126-asset-read-ownership/docs/asset_authorization.md)
for request behavior, migration, consumer attachment validation, and the separate
display/sharing contract. These templates do not revoke signed file URLs.
