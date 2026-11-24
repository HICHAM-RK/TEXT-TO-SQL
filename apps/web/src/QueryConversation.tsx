import {Avatar} from '@astryxdesign/core/Avatar';
import {
  ChatComposer,
  ChatComposerInput,
  ChatLayout,
  ChatMessage,
  ChatMessageBubble,
  ChatMessageList,
  ChatSystemMessage,
  ChatToolCalls,
} from '@astryxdesign/core/Chat';
import {Markdown} from '@astryxdesign/core/Markdown';
import {Text} from '@astryxdesign/core/Text';

import type {ReviewedQueryResponse} from './api';

export function QueryConversation({
  query,
  isCompact,
  isNarrow,
}: {
  query: ReviewedQueryResponse;
  isCompact: boolean;
  isNarrow: boolean;
}) {
  const references = query.evidence?.references.length ?? 0;
  const checks = query.validation?.checks.length ?? 0;
  const hasArtifact =
    query.plan != null && query.candidate != null && query.validation != null;
  const isJoinedQuery = (query.plan?.relationship_ids.length ?? 0) > 0;
  const lifecycleNote =
    query.session.state === 'failed'
      ? 'The bounded execution attempt failed safely. Its approval was consumed, so this session cannot execute again.'
      : query.session.state === 'succeeded'
        ? 'The exact approved SQL executed once. Its approval is consumed and cannot be replayed.'
        : 'It still requires your approval before one execution.';
  const interpretation = isJoinedQuery
    ? `I matched your question to the reviewed **net revenue by customer segment** query and grounded the join in the relationship you approved.

**Interpretation**
- Grain: one result row per customer segment
- Measure: sum of net revenue
- Sources: the exact approved CSV collection and relationship

The server-owned SQL passed the Stage 2 deterministic checks, including the approved relationship path, and a bounded DuckDB explain. ${lifecycleNote}`
    : `I matched your question to the reviewed **net revenue by region** query and grounded every selected field in the active CSV catalog.

**Interpretation**
- Grain: one result row per region
- Measure: sum of net revenue
- Source: the approved \`uploaded_data\` catalog version

The server-owned SQL passed the Stage 2 deterministic checks and a bounded DuckDB explain. ${lifecycleNote}`;
  return (
    <ChatLayout
      density="compact"
      composer={
        <ChatComposer
          placeholder="Stage 2 accepts the reviewed question shown above"
          onSubmit={() => {}}
          input={<ChatComposerInput />}
          footerActions={
            <Text type="supporting" color="secondary">
              Read-only · unsupported questions abstain
            </Text>
          }
        />
      }>
      <ChatMessageList>
        <ChatSystemMessage variant="divider">Current analysis</ChatSystemMessage>
        <ChatMessage sender="user">
          <ChatMessageBubble>{query.question}</ChatMessageBubble>
        </ChatMessage>
        <ChatMessage sender="assistant" avatar={<Avatar name="QueryProof" size="md" />}>
          {hasArtifact && (
            <ChatToolCalls
              defaultIsExpanded
              calls={[
                {
                  name: 'inspect_catalog',
                  target: isNarrow
                    ? ''
                    : isCompact
                      ? 'catalog matched'
                      : `${query.plan?.relation_names.join(' + ')} · exact catalog version`,
                  status: 'complete',
                },
                {
                  name: 'match_reviewed_query',
                  target: isNarrow ? '' : `${references} approved references`,
                  status: 'complete',
                },
                {
                  name: 'bounded_explain',
                  target: isNarrow ? '' : `${checks} deterministic checks`,
                  status: 'complete',
                },
              ]}
            />
          )}
          <ChatMessageBubble variant="ghost">
            <Markdown density="compact">
              {hasArtifact
                ? interpretation
                : `I abstained because this customer-segment question requires an **approved relationship** between the uploaded files.

No SQL was generated, explained, approved, or executed. Review the CSV collection and explicitly approve the correct field mapping before trying this joined analysis.`}
            </Markdown>
          </ChatMessageBubble>
        </ChatMessage>
        <ChatSystemMessage>
          {hasArtifact
            ? 'SQL ready for review · no unresolved assumptions'
            : 'Analysis stopped · no SQL generated'}
        </ChatSystemMessage>
      </ChatMessageList>
    </ChatLayout>
  );
}
