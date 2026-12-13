import {Icon} from '@astryxdesign/core/Icon';
import {HStack, StackItem, VStack} from '@astryxdesign/core/Layout';
import {Section} from '@astryxdesign/core/Section';
import {Heading, Text} from '@astryxdesign/core/Text';

import {SparklesIcon} from '@heroicons/react/24/outline';

import type {ReviewedQueryResponse} from './api';

export function QueryConversation({
  query,
}: {
  query: ReviewedQueryResponse;
}) {
  const joined = (query.plan?.relationship_ids.length ?? 0) > 0;
  const hasCandidate = query.candidate != null;
  return (
    <Section variant="transparent" padding={4} height="100%">
      <VStack gap={5}>
        <Section variant="lilac" padding={3}>
          <VStack gap={1}>
            <Text type="label">Your question</Text>
            <Heading level={2}>{query.question}</Heading>
          </VStack>
        </Section>
        <VStack gap={3}>
          <HStack gap={2} vAlign="start">
            <StackItem size="static">
              <Icon icon={SparklesIcon} size="md" color="info" />
            </StackItem>
            <StackItem size="fill">
              <VStack gap={1}>
                <Heading level={3}>
                  {hasCandidate
                    ? 'What this analysis means'
                    : query.session.state === 'needs_clarification'
                      ? 'One detail needs clarification'
                      : query.session.state === 'blocked'
                        ? 'The analysis was blocked'
                        : 'No reviewed query is available'}
                </Heading>
                <Text color="secondary">
                  {hasCandidate
                    ? `Sum net revenue for each ${joined ? 'customer segment' : 'region'}, using the approved CSV catalog${joined ? ' and the relationship you selected' : ''}.`
                    : query.session.state === 'needs_clarification'
                      ? 'The question can change meaning without one more detail. No SQL was generated or executed.'
                      : query.session.state === 'blocked'
                        ? 'The current catalog or safety policy cannot support this request. No SQL was executed.'
                        : 'The reviewed workflow could not support this question with the current catalog. No SQL was generated or executed.'}
                </Text>
              </VStack>
            </StackItem>
          </HStack>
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
