import {useEffect, useState} from 'react';

import {Banner} from '@astryxdesign/core/Banner';
import {Button} from '@astryxdesign/core/Button';
import {Card} from '@astryxdesign/core/Card';
import {
  CheckboxList,
  CheckboxListItem,
} from '@astryxdesign/core/CheckboxList';
import {FileInput} from '@astryxdesign/core/FileInput';
import {HStack, StackItem, VStack} from '@astryxdesign/core/Layout';
import {
  MetadataList,
  MetadataListItem,
} from '@astryxdesign/core/MetadataList';
import {Section} from '@astryxdesign/core/Section';
import {
  Table,
  TableBody,
  TableCell,
  TableHeader,
  TableHeaderCell,
  TableRow,
} from '@astryxdesign/core/Table';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Token} from '@astryxdesign/core/Token';
import {useAnnounce} from '@astryxdesign/core/hooks';

import type {CsvSourceResponse} from './api';
import type {JourneyPhase} from './useCsvJourney';

const MAX_CSV_BYTES = 100 * 1024 * 1024;

interface SourceOnboardingProps {
  embedded?: boolean;
  source: CsvSourceResponse | null;
  phase: JourneyPhase;
  error: string | null;
  onUpload: (file: File) => Promise<void>;
  onAddFile: (file: File) => Promise<void>;
  onActivate: (approvedRelationshipIds: string[]) => Promise<void>;
}

export function SourceOnboarding({
  embedded = false,
  source,
  phase,
  error,
  onUpload,
  onAddFile,
  onActivate,
}: SourceOnboardingProps) {
  const [file, setFile] = useState<File | null>(null);
  const [selectionError, setSelectionError] = useState<string | null>(null);
  const announce = useAnnounce({hasReplace: true});
  const isUploading = phase === 'uploading';
  const isPreparing = phase === 'activating';

  useEffect(() => {
    if (error != null) announce(error, 'assertive');
  }, [announce, error]);

  const inspectCsv = async () => {
    if (file == null) {
      const message = 'Choose one CSV file before inspecting it.';
      setSelectionError(message);
      announce(message, 'assertive');
      return;
    }
    setSelectionError(null);
    announce('Uploading and inspecting the CSV.');
    await onUpload(file);
  };

  const activateCatalog = async (approvedRelationshipIds: string[]) => {
    announce('Approving the catalog for analysis.');
    await onActivate(approvedRelationshipIds);
  };

  return (
    <Section variant="transparent" padding={5} height="100%">
      <VStack
        gap={5}
        width="100%"
        maxWidth="var(--workspace-source)"
        style={{marginInline: 'auto'}}>
        {!embedded && <VStack gap={2}>
          <Text type="label" color="secondary">Data source</Text>
          <Heading level={1} type="display-3">
            {source == null ? 'Start with your data' : 'Review your data source'}
          </Heading>
          <Text color="secondary">
            Upload a CSV, verify its inferred structure, then approve that exact
            catalog before asking a question.
          </Text>
          <HStack gap={2} wrap="wrap">
            <Token label="CSV" />
            <Token label="Local DuckDB" />
            <Token label="Read-only execution" />
          </HStack>
        </VStack>}

        {error != null && (
          <Banner
            status="error"
            title="The request could not be completed"
            description={error}
          />
        )}

        {source == null ? (
          <Card padding={4}>
            <VStack gap={4}>
              <VStack gap={0}>
                <Heading level={2}>Connect a CSV source</Heading>
                <Text type="supporting" color="secondary">
                  Rows remain local and are excluded from prompts and general logs.
                </Text>
              </VStack>
              <FileInput
                label="Revenue data CSV"
                description="One .csv file, up to 100 MB. File rows stay out of prompts and logs."
                placeholder="Choose or drop a CSV file"
                accept=".csv,text/csv"
                maxSize={MAX_CSV_BYTES}
                mode="dropzone"
                isRequired
                isLoading={isUploading}
                value={file}
                onChange={(nextFile) => {
                  setFile(nextFile instanceof File ? nextFile : null);
                  setSelectionError(null);
                }}
                status={
                  selectionError == null
                    ? undefined
                    : {type: 'error', message: selectionError}
                }
              />
              <HStack hAlign="end">
                <Button
                  label="Inspect CSV"
                  variant="primary"
                  isLoading={isUploading}
                  onClick={inspectCsv}
                />
              </HStack>
            </VStack>
          </Card>
        ) : (
          <CatalogReview
            key={source.catalog.version}
            source={source}
            isAddingFile={phase === 'adding_file'}
            isPreparing={isPreparing}
            onAddFile={onAddFile}
            onPrepare={activateCatalog}
          />
        )}
      </VStack>
    </Section>
  );
}

function CatalogReview({
  source,
  isAddingFile,
  isPreparing,
  onAddFile,
  onPrepare,
}: {
  source: CsvSourceResponse;
  isAddingFile: boolean;
  isPreparing: boolean;
  onAddFile: (file: File) => Promise<void>;
  onPrepare: (approvedRelationshipIds: string[]) => Promise<void>;
}) {
  const [relatedFile, setRelatedFile] = useState<File | null>(null);
  const [selectedRelationships, setSelectedRelationships] = useState<string[]>(
    source.catalog.relationship_ids,
  );
  const isActive = source.source.status === 'active';
  const fieldCount = source.catalog.relations.reduce(
    (total, relation) => total + relation.fields.length,
    0,
  );
  const totalSize = source.files.reduce(
    (total, sourceFile) => total + sourceFile.size_bytes,
    0,
  );
  const hasUnapprovedProposals =
    !isActive &&
    source.relationship_proposals.length > 0 &&
    selectedRelationships.length === 0;

  const addRelatedFile = async () => {
    if (relatedFile == null) return;
    await onAddFile(relatedFile);
  };

  const activateCatalog = async () => {
    await onPrepare(selectedRelationships);
  };

  return (
    <VStack gap={4}>
      <Banner
        status={isActive ? 'success' : 'info'}
        title={isActive ? 'Catalog approved' : 'CSV inspected—review required'}
        description={
          isActive
            ? 'This exact catalog and its approved relationships can ground the reviewed query.'
            : 'Check every inferred field. Relationship suggestions stay unapproved until you select them.'
        }
      />

      <Card padding={0}>
        <Section variant="transparent" padding={4} dividers={['bottom']}>
          <HStack gap={3} vAlign="center" wrap="wrap">
            <StackItem size="fill">
              <VStack gap={0}>
                <Heading level={3}>
                  {source.files.length === 1
                    ? source.files[0]?.original_name
                    : `${source.files.length} related CSV files`}
                </Heading>
                <Text type="supporting" color="secondary">
                  {source.files
                    .map(
                      (sourceFile) =>
                        `${sourceFile.original_name} → ${sourceFile.relation_name}`,
                    )
                    .join(' · ')}
                </Text>
              </VStack>
            </StackItem>
            <Token label={isActive ? 'Active' : 'Awaiting review'} />
          </HStack>
        </Section>
        <Section variant="transparent" padding={4}>
          <VStack gap={4}>
            <MetadataList columns={4} label={{position: 'top'}}>
              <MetadataListItem label="Files">
                {source.files.length}
              </MetadataListItem>
              <MetadataListItem label="Total size">
                {formatBytes(totalSize)}
              </MetadataListItem>
              <MetadataListItem label="Fields">
                {fieldCount}
              </MetadataListItem>
              <MetadataListItem label="Relationships">
                {isActive
                  ? `${source.catalog.relationship_count} approved`
                  : `${source.relationship_proposals.length} proposed`}
              </MetadataListItem>
            </MetadataList>

            <Table density="compact" dividers="grid">
              <TableHeader>
                <TableRow>
                  <TableHeaderCell>Relation</TableHeaderCell>
                  <TableHeaderCell>Field</TableHeaderCell>
                  <TableHeaderCell>Inferred type</TableHeaderCell>
                  <TableHeaderCell>Nullable</TableHeaderCell>
                </TableRow>
              </TableHeader>
              <TableBody>
                {source.catalog.relations.flatMap((relation) =>
                  relation.fields.map((field) => (
                    <TableRow key={`${relation.name}.${field.name}`}>
                      <TableCell>{relation.name}</TableCell>
                      <TableCell>{field.name}</TableCell>
                      <TableCell>{field.data_type}</TableCell>
                      <TableCell>{field.is_nullable ? 'Yes' : 'No'}</TableCell>
                    </TableRow>
                  )),
                )}
              </TableBody>
            </Table>

            {!isActive && (
              <Section variant="blue" padding={3}>
                <VStack gap={3}>
                  <VStack gap={0}>
                    <Text type="label" weight="semibold">
                      Add a related CSV
                    </Text>
                    <Text type="supporting" color="secondary">
                      The filename becomes a relation. Matching field names are
                      only proposed as relationships.
                    </Text>
                  </VStack>
                  <FileInput
                    label="Related CSV file"
                    isLabelHidden
                    placeholder="Choose another CSV file"
                    accept=".csv,text/csv"
                    maxSize={MAX_CSV_BYTES}
                    mode="input"
                    isLoading={isAddingFile}
                    value={relatedFile}
                    onChange={(nextFile) =>
                      setRelatedFile(nextFile instanceof File ? nextFile : null)
                    }
                  />
                  <HStack hAlign="end">
                    <Button
                      label="Add and inspect file"
                      variant="secondary"
                      isDisabled={relatedFile == null}
                      isLoading={isAddingFile}
                      onClick={addRelatedFile}
                    />
                  </HStack>
                </VStack>
              </Section>
            )}

            {source.relationship_proposals.length > 0 && (
              <CheckboxList
                label="Approve relationships"
                description="Shared field names are suggestions only. Select only mappings you have verified; unchecked files cannot be joined."
                value={selectedRelationships}
                onChange={setSelectedRelationships}
                hasDividers
                isReadOnly={isActive}>
                {source.relationship_proposals.map((proposal) => (
                  <CheckboxListItem
                    key={proposal.proposal_id}
                    value={proposal.proposal_id}
                    label={`${proposal.left_relation}.${proposal.left_field} ↔ ${proposal.right_relation}.${proposal.right_field}`}
                    description="Required before these relations may be joined."
                  />
                ))}
              </CheckboxList>
            )}

            {hasUnapprovedProposals && (
              <Banner
                status="warning"
                title="No relationship selected"
                description="You may approve this catalog without a relationship, but the customer-segment query will abstain and no SQL will be generated."
              />
            )}

            <HStack hAlign="end">
              <Button
                label={
                  isActive
                    ? 'Use approved catalog'
                    : hasUnapprovedProposals
                      ? 'Approve with no relationships'
                    : selectedRelationships.length > 0
                      ? 'Approve catalog and relationships'
                      : 'Approve catalog'
                }
                variant="primary"
                isLoading={isPreparing}
                onClick={activateCatalog}
              />
            </HStack>
          </VStack>
        </Section>
      </Card>
    </VStack>
  );
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
