import { VStack } from "@astryxdesign/core/Layout";
import { Section } from "@astryxdesign/core/Section";
import { Heading, Text } from "@astryxdesign/core/Text";
import type { ReviewedQueryResponse } from "./api";

export function QueryConversation({
  query,
}: {
  query: ReviewedQueryResponse;
  isCompact: boolean;
  isNarrow: boolean;
}) {
  const joined = (query.plan?.relationship_ids.length ?? 0) > 0;
  const hasCandidate = query.candidate != null;
  return (
    <Section variant="transparent" padding={5}>
      <VStack gap={5} maxWidth="var(--editorial-content)">
        <Text type="label">Your question</Text>
        <Heading level={2} type="display-3">
          {query.question}
        </Heading>
        <VStack gap={3}>
          <Heading level={3}>
            {hasCandidate
              ? "What this analysis means"
              : "A relationship needs your review"}
          </Heading>
          <Text color="secondary">
            {hasCandidate
              ? `Sum net revenue for each ${joined ? "customer segment" : "region"}, using the approved CSV catalog${joined ? " and the relationship you selected" : ""}.`
              : "The files have no approved relationship for this question. No SQL was generated or executed. Return to Data source to review the collection."}
          </Text>
        </VStack>
        {hasCandidate && (
          <VStack gap={3}>
            <Text type="label">
              {query.session.state === "succeeded"
                ? "Analysis complete"
                : query.session.state === "failed"
                  ? "Execution could not finish"
                  : "Ready for your review"}
            </Text>
            <Text color="secondary">
              {query.session.state === "succeeded"
                ? "Your approved SQL ran once. Explore the result table, or inspect the SQL and evidence used."
                : query.session.state === "failed"
                  ? "This attempt consumed its approval. Start a new analysis before trying again."
                  : "Review the SQL and evidence, then approve one read-only execution. No results are available until it runs."}
            </Text>
            <Text type="supporting">
              {query.evidence?.references.length ?? 0} evidence references ·{" "}
              {query.validation?.checks.length ?? 0} validation checks
            </Text>
          </VStack>
        )}
      </VStack>
    </Section>
  );
}
