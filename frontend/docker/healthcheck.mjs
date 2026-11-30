// Container health check: is the Next.js server answering? (spec 16 §13, liveness)
// Run by Docker inside the web container; uses only Node's built-in fetch.
// Anything below 500 counts as alive (a redirect or 404 still means the
// server is up).

try {
  const response = await fetch("http://127.0.0.1:3000/", {
    redirect: "manual",
    signal: AbortSignal.timeout(3000),
  });
  process.exit(response.status < 500 ? 0 : 1);
} catch (error) {
  console.error(`health check failed: ${error}`);
  process.exit(1);
}
