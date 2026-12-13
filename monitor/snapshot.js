receive(JSON.stringify({
  "project": "Tile atlas",
  "tasks": [
    {
      "task": "label-spacing",
      "owner": "astra",
      "pending": "fable",
      "state": "active",
      "updated": "2026-01-01T10:48:00+00:00",
      "after": null,
      "events": [
        {
          "actor": "astra",
          "action": "handoff",
          "pending": "fable",
          "created": "2026-01-01T10:48:00+00:00"
        },
        {
          "actor": "astra",
          "action": "resume",
          "pending": null,
          "created": "2026-01-01T10:42:00+00:00"
        },
        {
          "actor": "astra",
          "action": "block",
          "pending": null,
          "created": "2026-01-01T10:36:00+00:00"
        },
        {
          "actor": "astra",
          "action": "claim",
          "pending": null,
          "created": "2026-01-01T10:30:00+00:00"
        }
      ]
    },
    {
      "task": "zoom-shortcuts",
      "owner": "opus",
      "pending": null,
      "state": "active",
      "updated": "2026-01-01T10:44:00+00:00",
      "after": null,
      "events": [
        {
          "actor": "opus",
          "action": "claim",
          "pending": null,
          "created": "2026-01-01T10:44:00+00:00"
        }
      ]
    },
    {
      "task": "terrain-previews",
      "owner": "astra",
      "pending": null,
      "state": "active",
      "updated": "2026-01-01T10:40:00+00:00",
      "after": null,
      "events": [
        {
          "actor": "astra",
          "action": "claim",
          "pending": null,
          "created": "2026-01-01T10:40:00+00:00"
        }
      ]
    },
    {
      "task": "cache-review",
      "owner": "fable",
      "pending": null,
      "state": "active",
      "updated": "2026-01-01T10:36:00+00:00",
      "after": "tile-cache",
      "events": [
        {
          "actor": "fable",
          "action": "claim",
          "pending": null,
          "created": "2026-01-01T10:36:00+00:00"
        }
      ]
    },
    {
      "task": "tile-cache",
      "owner": "neon",
      "pending": null,
      "state": "blocked",
      "updated": "2026-01-01T10:32:00+00:00",
      "after": null,
      "events": [
        {
          "actor": "neon",
          "action": "block",
          "pending": null,
          "created": "2026-01-01T10:32:00+00:00"
        },
        {
          "actor": "neon",
          "action": "claim",
          "pending": null,
          "created": "2026-01-01T10:26:00+00:00"
        }
      ]
    },
    {
      "task": "map-controls",
      "owner": "opus",
      "pending": null,
      "state": "ready",
      "updated": "2026-01-01T10:28:00+00:00",
      "after": null,
      "events": [
        {
          "actor": "opus",
          "action": "ready",
          "pending": null,
          "created": "2026-01-01T10:28:00+00:00"
        },
        {
          "actor": "opus",
          "action": "claim",
          "pending": null,
          "created": "2026-01-01T10:22:00+00:00"
        }
      ]
    },
    {
      "task": "map-legend",
      "owner": "neon",
      "pending": null,
      "state": "done",
      "updated": "2026-01-01T10:24:00+00:00",
      "after": null,
      "events": [
        {
          "actor": "neon",
          "action": "done",
          "pending": null,
          "created": "2026-01-01T10:24:00+00:00"
        },
        {
          "actor": "neon",
          "action": "claim",
          "pending": null,
          "created": "2026-01-01T10:18:00+00:00"
        }
      ]
    }
  ],
  "agents": [
    "astra",
    "fable",
    "opus",
    "neon"
  ],
  "example": true,
  "queue": {
    "running": 1,
    "waiting": 2,
    "jobs": [
      {"state": "running", "label": "Terrain previews", "seconds": 192},
      {"state": "waiting", "label": "Label snapshots", "seconds": 78},
      {"state": "waiting", "label": "Control snapshots", "seconds": 34}
    ]
  },
  "sampled": 1767264600000
}))
