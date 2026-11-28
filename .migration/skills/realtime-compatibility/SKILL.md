---
name: realtime-compatibility
description: Preserve realtime transport contracts (Socket.IO, WebSocket, SSE): connection, auth, event shapes, ordering, acknowledgements and reconnect. Use when a migration touches a realtime server or client; not for request/response APIs.
---

# Realtime compatibility

## Required inputs

- The realtime inventory: transport, library and protocol version, namespaces/rooms, events, auth handshake.
- `migration-project/contracts/events.md` and the deployed client versions that connect.
- Characterization traces of connect, emit, acknowledge, disconnect and reconnect against the legacy server.

## Procedure

1. Identify the actual protocol. Socket.IO is not raw WebSocket: it adds the Engine.IO handshake, long-polling
   fallback, packet framing, namespaces, rooms and acknowledgements.
2. Document every event: direction, name, payload schema, acknowledgement, ordering guarantees, rate limits and
   delivery semantics (at-most/at-least once).
3. Record authentication and authorization at handshake and per event, plus session expiry during a connection.
4. Choose the replacement: a compatible Socket.IO server implementation for Rust when deployed clients use Socket.IO,
   or a coordinated protocol migration with versioned clients and an owner decision. Default transport otherwise is
   Axum WebSockets.
5. Replay recorded client scripts against both servers: connect, join, emit, acknowledge, server push, forced
   disconnect, reconnect with backoff and missed-event recovery. Compare sequences, not just final state.
6. Test concurrency: many clients, slow consumers, backpressure and server restart.
7. Store traces and comparisons as evidence and submit for independent review.

## Constraints

- Never assume Socket.IO and raw WebSocket are interchangeable.
- Do not break clients already installed on devices; a protocol change needs a compatibility period.
- Fixtures and traces must not contain real user content or tokens.

## Completion

Recorded client scripts produce equivalent event sequences against both servers, including reconnect and auth
expiry, with receipts and an independent review.

## Does not apply

- Request/response endpoints: `api-contract-preservation`.
- Push notifications (APNs/FCM): handled in the mobile skills.
