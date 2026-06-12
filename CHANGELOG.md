# Changelog

## Unreleased

- Added an isolated Docker Compose integration-test profile with a studio-videos snapshot
  stub.
- Added HTTP-level integration smoke tests for health, playlist creation, placeholder and
  linked items, refresh-items, listing, and export.
- Fixed the Postgres migration path for pre-created playlist enum types in `0001`.
- Corrected the default studio-videos API URL to port `5003`.
