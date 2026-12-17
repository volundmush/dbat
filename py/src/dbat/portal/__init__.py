"""The Portal (PORT_HISTORY.md §8.26): a process of its own, which holds the telnet players' connections, logs
them in over the REST API, and plays over the WebSocket, so that they stay connected while the game restarts.

It has nothing of the game's world, its database or its web server in it (tests/test_portal.py checks what it
imports): it starts at once, and there is little in it to crash."""
