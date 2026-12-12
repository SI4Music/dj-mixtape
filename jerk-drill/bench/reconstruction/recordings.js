"use strict";

function createRecordingSources() {
  const entries = new Map();

  function retain(paths) {
    const keep = new Set(paths);
    for (const [path, entry] of entries) {
      if (keep.has(path)) continue;
      entries.delete(path);
      entry.controller.abort();
      if (entry.url) URL.revokeObjectURL(entry.url);
    }
  }

  function load(path) {
    if (entries.has(path)) return entries.get(path).promise;
    if (!window.fetch || !window.AbortController || !URL.createObjectURL) return Promise.resolve(path);
    const entry = {controller: new AbortController(), url: null, promise: null};
    entries.set(path, entry);
    entry.promise = fetch(path, {headers: {Range: "bytes=0-1"}, signal: entry.controller.signal})
      .then(async (response) => {
        if (response.status === 206) return path;
        if (!response.ok) throw new Error("Recording could not load");
        // Some static hosts send the complete file for a range request. A local
        // media URL gives these responses a seekable timeline on mobile, too.
        const blob = await response.blob();
        if (entry.controller.signal.aborted) throw new DOMException("Cancelled", "AbortError");
        const type = path.endsWith(".mp3") ? "audio/mpeg" : "audio/mp4";
        entry.url = URL.createObjectURL(blob.type === type ? blob : blob.slice(0, blob.size, type));
        return entry.url;
      })
      .catch((error) => {
        if (entry.controller.signal.aborted) throw error;
        // Let the native player try its own media request when fetch is unavailable.
        return path;
      });
    return entry.promise;
  }

  return {load, retain};
}
