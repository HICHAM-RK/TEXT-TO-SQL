import {useState} from 'react';

import {Banner} from '@astryxdesign/core/Banner';
import {Button} from '@astryxdesign/core/Button';
import {ChatComposer} from '@astryxdesign/core/Chat';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {Section} from '@astryxdesign/core/Section';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Token} from '@astryxdesign/core/Token';

import type {CsvSourceResponse} from './api';
import {
  REVIEWED_JOIN_QUESTION,
  REVIEWED_QUESTION,
} from './useCsvJourney';
import type {JourneyPhase} from './useCsvJourney';

export function QuestionComposer({
  source,
  phase,
  error,
  onSubmit,
}: {
  source: CsvSourceResponse;
  phase: JourneyPhase;
  error: string | null;
  onSubmit: (question: string) => Promise<void>;
}) {
  const supportedQuestion =
    source.files.length > 1 ? REVIEWED_JOIN_QUESTION : REVIEWED_QUESTION;
  const isJoinQuestionBlocked =
    source.files.length > 1 && source.catalog.relationship_count === 0;
  const [question, setQuestion] = useState('');
  const isSubmitting = phase === 'submitting';

  const submit = async (value: string) => {
    const normalized = value.trim();
    if (normalized.length === 0 || isSubmitting) return;
    await onSubmit(normalized);
  };

  return (
    <Section variant="transparent" padding={5}>
      <VStack gap={6} maxWidth="var(--editorial-content)">
        <VStack gap={2}>
          <Text type="label">New analysis</Text>
          <Heading level={2} type="display-3">
            Ask a question about your data
          </Heading>
          <Text color="secondary">
            {isJoinQuestionBlocked
              ? 'This collection has no approved relationship, so the customer-segment question will abstain without producing SQL.'
              : 'The current reviewed workflow supports the revenue question below. Other questions are accepted, but the agent will abstain instead of guessing when it has no approved query.'}
          </Text>
        </VStack>

        <HStack gap={2} wrap="wrap">
          <Token label={`${source.files.length} CSV ${source.files.length === 1 ? 'file' : 'files'}`} />
          <Token label={`${source.catalog.relations.length} ${source.catalog.relations.length === 1 ? 'relation' : 'relations'}`} />
          <Token label="Catalog approved" />
        </HStack>

        {error != null && (
          <Banner
            status="error"
            title="The question could not be prepared"
            description={error}
          />
        )}

        {isJoinQuestionBlocked && (
          <Banner
            status="warning"
            title="A relationship is required"
            description="Return to Data source and approve the verified customer relationship before expecting a join query. You may still submit the question to verify the safe abstention path."
          />
        )}

        <ChatComposer
          value={question}
          onChange={setQuestion}
          onSubmit={(value) => void submit(value)}
          placeholder="Ask anything about your data…"
          density="spacious"
          elevation="none"
          isDisabled={isSubmitting}
          headerContext={
            <Text type="supporting" color="secondary">
              {source.files.map((file) => file.original_name).join(' · ')}
            </Text>
          }
          footerActions={
            <Text type="supporting" color="secondary">
              Review and approval are required before execution
            </Text>
          }
          status={
            error == null ? undefined : {type: 'error', message: error}
          }
        />

        <VStack gap={2}>
          <Text type="label">
            {isJoinQuestionBlocked
              ? 'Question blocked by the current catalog'
              : 'Supported question for this source'}
          </Text>
          <HStack gap={2} wrap="wrap">
            <Button
              label={supportedQuestion}
              variant="secondary"
              onClick={() => setQuestion(supportedQuestion)}
              isDisabled={isSubmitting}
            />
            <Button
              label="Prepare reviewed query"
              variant="primary"
              onClick={() => void submit(question)}
              isLoading={isSubmitting}
              isDisabled={question.trim().length === 0}
            />
          </HStack>
        </VStack>
      </VStack>
    </Section>
  );
}
