# Reference image viewer

The viewer is a standalone browser component. Copy the two files in `web/`
into any application's static directory and load the CSS and JavaScript.
The optional Python `resource` helper serves those files in the current
applications. The viewer itself requires no Python, database, library or plugin.

```html
<link rel="stylesheet" href="/static/reference-viewer.css">
<script src="/static/reference-viewer.js"></script>
<div id="viewer"></div>
<script>
  const viewer = ReferenceViewer.mount(document.getElementById("viewer"), {
    source: "/images/full-size.jpg",
    metadata: {
      title: "Harbour study",
      description: "Afternoon light",
      fields: {"Format": "JPEG"}
    }
  });
  // Call viewer.destroy() when removing the host.
</script>
```

`source` accepts a browser-fetchable URL or a Blob. Supply the full-resolution
image. The caller owns source resolution, permissions and any storage access.
`metadata` is optional display text. Its `fields` object accepts labelled
values. Pixel dimensions and zoom are calculated from the decoded image.
An optional `errorHint` adds application-specific recovery guidance.

Use `ReferenceViewer.open(options)` for a modal viewer or
`ReferenceViewer.mount(host, options)` for an inline viewer. Both use the same
options. A mounted viewer exposes `destroy()` for cleanup. A modal closes and
cleans up automatically.

IRL and VRL each provide their own source URL and metadata. Neither imports
the other library to use the viewer. Standalone VRL includes the shared static
files in its Python package.
