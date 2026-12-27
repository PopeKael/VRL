# Architecture and API

## Boundaries

The Python service owns the catalogue, image validation, thumbnails and the local HTTP interface. The browser uses the same API as external clients. SQLite and managed image files live under the configured data directory. Named source roots point to existing archives and are opened read-only.

The optional Ariadne bridge proxies a restricted set of VRL routes over loopback. Ariadne owns generation, GPU admission and provider-specific workflows. Its Image Studio adapter converts an approved image into a ComfyUI image-to-image input. Its Video Studio adapter supplies an approved image to the existing source upload control.

The library operations live in `vrl.library.Library`. A future MCP server can wrap these operations or the HTTP API without importing Ariadne. No MCP transport is included in Phase 1.

## Storage schema

| Table | Contents |
| --- | --- |
| assets | UUID, SHA-256, legacy kind, origin, purpose, title, description, JSON tags and provenance, extracted source metadata, approval, source root and relative path, MIME type, dimensions and creation time |
| refs | UUID, name, category, description, JSON tags, optional approved master asset and creation time |
| versions | Reference and asset IDs, ordered ordinal and creation time |
| events | Append-only operation snapshots with entity ID, action and timestamp |

`catalogue.sqlite3` uses schema version 2. On opening a version 1 catalogue, VRL adds `origin`, `purpose` and `source_metadata`. Photograph and generated kinds retain their origin. The production kind becomes origin `other` and purpose `production`. Existing IDs, files and legacy kind remain intact. Old records have an empty source metadata object until a future explicit enrichment. The legacy kind API remains available for existing clients.

Managed uploads reside in `assets/<sha256>.<extension>`. Linked files retain their original location, represented by a root alias and relative path. Restore the same root aliases in the local configuration when migrating. Reads verify the stored hash and refuse changed source content. The catalogue never renames, deletes or edits originals.

Approval is per asset. A reference master must be an approved member of that reference. Versions remain in the catalogue when a newer version is added. History records metadata changes and reference membership changes.

## HTTP API v1

All JSON writes use `Content-Type: application/json`. IDs are UUID strings. Successful creates return HTTP 201, other successful operations return 200. Errors return an `error` field. Duplicate registration returns 409 with the existing `asset_id`.

| Method and path | Operation |
| --- | --- |
| GET /api/v1/info | Categories, origins, purposes, legacy kinds, root aliases and limits |
| GET /api/v1/assets | List assets with optional `q`, `origin`, `purpose`, legacy `kind`, `category`, `approved`, `offset` and `limit` |
| POST /api/v1/inspect | Inspect a linked file or upload without creating an asset |
| POST /api/v1/assets | Register a linked file or base64 upload |
| GET /api/v1/assets/{id} | Asset metadata |
| PATCH /api/v1/assets/{id} | Update title, description, tags, origin, purpose, provenance or approval |
| GET /api/v1/assets/{id}/content | Original image bytes |
| GET /api/v1/assets/{id}/thumbnail | JPEG thumbnail |
| GET /api/v1/assets/{id}/history | Asset event snapshots |
| GET /api/v1/references | Reference identities and ordered versions |
| POST /api/v1/references | Create an identity and optionally attach assets |
| PATCH /api/v1/references/{id} | Edit identity, append asset IDs or select a master |
| GET /api/v1/references/{id}/history | Reference event snapshots |

Asset registration requires `title` and either `root` with `path`, or `data` containing base64 image bytes. Use `origin` (`photograph`, `generated`, `other`), `purpose` (`unspecified`, `reference`, `production`, `other`), `description`, `tags`, `approved` and a JSON object `provenance` as needed. Legacy `kind` values remain accepted. Categories belong to reference identities.

```json
{"title":"Studio portrait","origin":"photograph","purpose":"reference","root":"photos","path":"Portraits/portrait.jpg","tags":["portrait"]}
```

Approve the returned asset with a PATCH containing `{"approved":true}`. Create the identity using `name`, `category`, `asset_ids` and optionally `master_id`. Categories are characters, environments, objects, costumes, poses and visual styles. PATCH with `asset_ids` appends versions. Set `master_id` to null to clear a master.

### Inspection and review

POST the same source fields to `/api/v1/inspect`. Uploads also supply `filename` and may include up to four `sidecars` with `name` and base64 `data`. Linked files discover adjacent JSON, XMP and TXT companions within the configured root. Each sidecar is limited to 256 KiB.

The response includes `facts` with filename, dimensions, format, SHA-256, extracted metadata and sidecars, a base64 JPEG `thumbnail`, editable `suggestions`, field `sources` and an optional `duplicate_id`. Inspection does not write a catalogue record. Registration can include `expected_sha256` to reject a source changed since inspection. Extracted facts are saved separately from editable provenance. Metadata extraction is bounded, and the source image is never rewritten. Original embedded metadata remains in the source bytes.

Title and description prefer embedded XMP, IPTC, EXIF or image text as applicable, then companion metadata, then filename and directory context. Origin detection is a suggestion and can be changed. Generation text and companion JSON can supply provenance. The review dialog uses a landscape or portrait preview box and retains the full image.

### Backup and rollback

Before starting the new version against an existing catalogue, make a consistent database snapshot with `python scripts/backup_catalogue.py --data <data-directory>`. Back up the managed `assets` directory and local root configuration separately. Linked originals remain outside the catalogue.

To roll back, stop VRL, preserve the current data directory, restore the pre-migration SQLite snapshot and its matching managed files and configuration, then start the previous version. The older application cannot open schema version 2. Do not restore over the only copy of the current catalogue.

Asset lists return `items` and `total`. Each item includes a `references` list. Search currently scans catalogue metadata in memory. The API provides no delete endpoint.

## Security

The server binds to IPv4 loopback, validates Host headers and rejects cross-site browser requests. JSON writes reject mismatched browser origins. Root paths are resolved and constrained to the configured directories. This is a single-user local service without authentication. Do not expose its port or proxy to untrusted networks. Local processes with access to the port can read and change the catalogue.
