// Run once after Neo4j is up (week 3). Uniqueness makes MERGE loads idempotent.
CREATE CONSTRAINT case_id IF NOT EXISTS FOR (n:Case) REQUIRE n.case_id IS UNIQUE;
CREATE CONSTRAINT person_id IF NOT EXISTS FOR (n:Person) REQUIRE n.person_id IS UNIQUE;
CREATE CONSTRAINT phone_number IF NOT EXISTS FOR (n:Phone) REQUIRE n.normalized_number IS UNIQUE;
CREATE CONSTRAINT location_norm IF NOT EXISTS FOR (n:Location) REQUIRE n.normalized_location IS UNIQUE;
CREATE CONSTRAINT event_id IF NOT EXISTS FOR (n:Event) REQUIRE n.event_id IS UNIQUE;

// Provenance rule: every relationship that comes from a report carries
//   source_doc, span_start, span_end (and page once PDFs are used).
// Event nodes carry: timestamp_raw, timestamp_normalized, temporal_status
//   (explicit | relative | unanchored), temporal_confidence.
// CANDIDATE_LINK carries: link_type, rationale, evidence_refs[].
