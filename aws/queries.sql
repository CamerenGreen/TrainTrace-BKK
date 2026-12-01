SELECT count(*) AS directed_pairs FROM od_matrix;
SELECT origin_id, destination_id, estimated_minutes, estimated_fare_thb, transfers, path
FROM od_matrix WHERE origin_id = 'bts-sukhumvit:CEN'
ORDER BY estimated_minutes;
SELECT origin_id, destination_id, count(*) FROM od_matrix
GROUP BY origin_id, destination_id HAVING count(*) > 1;
