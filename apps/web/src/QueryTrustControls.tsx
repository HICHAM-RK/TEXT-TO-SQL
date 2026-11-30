import {useState} from 'react';

import {Banner} from '@astryxdesign/core/Banner';
import {Button} from '@astryxdesign/core/Button';
import {Divider} from '@astryxdesign/core/Divider';
import {HStack, StackItem, VStack} from '@astryxdesign/core/Layout';
import {Section} from '@astryxdesign/core/Section';
import {TextArea} from '@astryxdesign/core/TextArea';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Token} from '@astryxdesign/core/Token';

import type {
  FeedbackRating,
  FeedbackSubmissionResponse,
  ProgressEvent,
  ReviewedQueryResponse,
} from './api';

export function ProgressSummary({
  events,
  isConnected,
  isExecuting,
}: {
  events: ProgressEvent[];
  isConnected: boolean;
  isExecuting: boolean;
}) {
  if (events.length === 0 && !isExecuting) return null;
  const latest = events.at(-1);
  return (
    <Section variant="muted" padding={3}>
      <VStack gap={2}>
        <HStack gap={2} vAlign="center" wrap="wrap">
          <StackItem size="fill">
            <Text type="label" weight="semibold">
              {latest?.displayMessage ?? 'Preparing the bounded execution'}
            </Text>
          </StackItem>
          <Token
            label={
              isExecuting
                ? isConnected
                  ? 'Live progress'
                  : 'Executing'
                : `${events.length} recorded events`
            }
          />
        </HStack>
        <Text type="supporting" color="secondary">
          Only server-approved workflow events are shown. Prompts, rows, and hidden reasoning are excluded.
        </Text>
      </VStack>
    </Section>
  );
}

export function SqlRevisionControl({
  query,
  isSubmitting,
  onRevise,
}: {
  query: ReviewedQueryResponse;
  isSubmitting: boolean;
  onRevise: (sql: string) => Promise<void>;
}) {
  const candidate = query.candidate;
  const [isEditing, setIsEditing] = useState(false);
  const [draft, setDraft] = useState(candidate?.sql ?? '');

  if (candidate == null || query.session.state !== 'awaiting_approval') return null;
  if (!isEditing) {
    return (
      <HStack gap={2} vAlign="center" wrap="wrap">
        <StackItem size="fill">
          <Text type="supporting" color="secondary">
            Need a change? Create a new candidate revision and validate it again before approval.
          </Text>
        </StackItem>
        <Button
          label="Edit SQL"
          variant="secondary"
          size="sm"
          onClick={() => setIsEditing(true)}
        />
      </HStack>
    );
  }

  const isUnchanged = draft.trim() === candidate.sql.trim();
  return (
    <Section variant="muted" padding={3}>
      <VStack gap={3}>
        <TextArea
          label="Revised SQL"
          description="Saving creates a new candidate revision. Any existing validation and approval are invalidated until the server validates this exact SQL."
          value={draft}
          onChange={setDraft}
          rows={10}
          hasSpellCheck={false}
          maxLength={20_000}
          isDisabled={isSubmitting}
        />
        <HStack gap={2} hAlign="end" wrap="wrap">
          <Button
            label="Cancel"
            variant="ghost"
            size="sm"
            isDisabled={isSubmitting}
            onClick={() => {
              setDraft(candidate.sql);
              setIsEditing(false);
            }}
          />
          <Button
            label="Save and revalidate"
            variant="primary"
            size="sm"
            isDisabled={draft.trim().length === 0 || isUnchanged}
            isLoading={isSubmitting}
            onClick={() => void onRevise(draft)}
          />
        </HStack>
      </VStack>
    </Section>
  );
}

export function FeedbackPanel({
  feedback,
  isSubmitting,
  onSubmit,
}: {
  feedback: FeedbackSubmissionResponse | null;
  isSubmitting: boolean;
  onSubmit: (
    rating: FeedbackRating,
    correction?: {correctedMeaning?: string; correctedSql?: string},
  ) => Promise<void>;
}) {
  const [isCorrecting, setIsCorrecting] = useState(false);
  const [correctedMeaning, setCorrectedMeaning] = useState('');
  const [correctedSql, setCorrectedSql] = useState('');

  if (feedback != null) {
    return (
      <Banner
        status="success"
        title="Feedback recorded"
        description={
          feedback.review_candidate == null
            ? 'Your judgment is attached to this Query Session.'
            : 'Your proposed correction is pending human review and is not yet retrieval-eligible.'
        }
      />
    );
  }

  return (
    <VStack gap={3}>
      <Divider />
      <VStack gap={1}>
        <Heading level={3}>Was this analysis correct?</Heading>
        <Text color="secondary">
          Feedback improves the reviewed workflow. Corrections remain pending until a human approves them.
        </Text>
      </VStack>
      <HStack gap={2} wrap="wrap">
        <Button
          label="Correct"
          variant="secondary"
          size="sm"
          isLoading={isSubmitting}
          onClick={() => void onSubmit('correct')}
        />
        <Button
          label="Incorrect"
          variant="secondary"
          size="sm"
          isDisabled={isSubmitting}
          onClick={() => void onSubmit('incorrect')}
        />
        <Button
          label="Suggest a correction"
          variant="ghost"
          size="sm"
          isDisabled={isSubmitting}
          onClick={() => setIsCorrecting((current) => !current)}
        />
      </HStack>
      {isCorrecting && (
        <Section variant="muted" padding={3}>
          <VStack gap={3}>
            <TextArea
              label="Corrected meaning"
              description="Describe what the question should mean. You may also propose SQL below."
              value={correctedMeaning}
              onChange={setCorrectedMeaning}
              rows={3}
              maxLength={4_000}
              isOptional
              isDisabled={isSubmitting}
            />
            <TextArea
              label="Proposed SQL"
              description="This proposal will not run or enter retrieval until it passes human review."
              value={correctedSql}
              onChange={setCorrectedSql}
              rows={7}
              maxLength={20_000}
              isOptional
              hasSpellCheck={false}
              isDisabled={isSubmitting}
            />
            <HStack gap={2} hAlign="end" wrap="wrap">
              <Button
                label="Cancel"
                variant="ghost"
                size="sm"
                isDisabled={isSubmitting}
                onClick={() => setIsCorrecting(false)}
              />
              <Button
                label="Submit for review"
                variant="primary"
                size="sm"
                isDisabled={
                  correctedMeaning.trim().length === 0 && correctedSql.trim().length === 0
                }
                isLoading={isSubmitting}
                onClick={() =>
                  void onSubmit('needs_correction', {
                    correctedMeaning: correctedMeaning.trim() || undefined,
                    correctedSql: correctedSql.trim() || undefined,
                  })
                }
              />
            </HStack>
          </VStack>
        </Section>
      )}
    </VStack>
  );
}
