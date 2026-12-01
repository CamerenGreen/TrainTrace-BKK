import { mkdirSync, writeFileSync } from 'node:fs';
import { STATIONS } from '../src/data/stations.ts';
import { findBestRoutes } from '../src/lib/routePlanner.ts';
const output = process.argv[2] ?? 'data-export';
mkdirSync(output, { recursive: true });
const rows = [];
for (const origin of STATIONS) {
  for (const destination of STATIONS) {
    if (origin.id === destination.id) continue;
    const { best } = findBestRoutes(origin.id, destination.id, 'fastest');
    if (!best) throw new Error(`No route: ${origin.id} -> ${destination.id}`);
    rows.push({ origin_id: origin.id, origin_name: origin.name, origin_line: origin.line,
      destination_id: destination.id, destination_name: destination.name, destination_line: destination.line,
      estimated_minutes: best.totalMinutes, estimated_fare_thb: best.totalFare,
      transfers: best.transfers, stops: best.stops, path: best.path.map(s => s.id), is_estimate: true });
  }
}
writeFileSync(`${output}/od-matrix.json`, JSON.stringify({ schema_version: 1, generated_at: new Date().toISOString(), station_count: STATIONS.length, rows }));
console.log(`Exported ${rows.length} directed pairs from ${STATIONS.length} platform nodes.`);
