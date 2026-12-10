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
    <Section variant="transparent" padding={5} height="100%">
      <VStack
        gap={5}
        width="100%"
        maxWidth="var(--workspace-composer)"
        style={{marginInline: 'auto'}}>
        <VStack gap={2} hAlign="center">
          <Text type="label" color="secondary">New analysis</Text>
          <Heading level={1} type="display-3" justify="center" textWrap="balance">
            What would you like to understand?
          </Heading>
          <Text color="secondary" justify="center">
            Ask one reviewed question about your approved CSV catalog.
          </Text>
          <HStack gap={2} wrap="wrap" hAlign="center">
            <Token label={`${source.files.length} CSV ${source.files.length === 1 ? 'file' : 'files'}`} />
            <Token label={`${source.catalog.relations.length} ${source.catalog.relations.length === 1 ? 'relation' : 'relations'}`} />
            <Token label="Catalog approved" />
          </HStack>
        </VStack>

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

        <Heading level={2} justify="center">Ask a question about your data</Heading>

        <ChatComposer
          value={question}
          onChange={setQuestion}
          onSubmit={(value) => void submit(value)}
          placeholder="Ask a reviewed question about your data…"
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

        <Section variant="blue" padding={3}>
          <VStack gap={3}>
            <VStack gap={0}>
              <Text type="label" weight="semibold">
                {isJoinQuestionBlocked
                  ? 'Question blocked by the current catalog'
                  : 'Reviewed question for this source'}
              </Text>
              <Text type="supporting" color="secondary">
                {isJoinQuestionBlocked
                  ? 'This question will safely abstain until the required relationship is approved.'
                  : 'Questions outside the reviewed workflow abstain instead of guessing.'}
              </Text>
            </VStack>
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
        </Section>
      </VStack>
    </Section>
  );
}
