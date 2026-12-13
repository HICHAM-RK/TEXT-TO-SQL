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
import {Icon} from '@astryxdesign/core/Icon';
import {Token} from '@astryxdesign/core/Token';
import {useAnnounce} from '@astryxdesign/core/hooks';
import {Trash2} from 'lucide-react';

import {readImportSample, type CsvSourceResponse} from './api';
import type {JourneyPhase} from './useCsvJourney';

const delimiters: Record<string, string> = {",": "comma", ";": "semicolon", "\t": "tab", "|": "pipe"};

interface SourceOnboardingProps {
  embedded?: boolean;
  source: CsvSourceResponse | null;
  phase: JourneyPhase;
  error: string | null;
  onUpload: (files: File[]) => Promise<boolean>;
  onAddFile: (file: File) => Promise<void>;
  onActivate: (approvedRelationshipIds: string[]) => Promise<void>;
  onInspectComplete?: () => void;
}

export function SourceOnboarding({
  embedded = false,
  source,
  phase,
  error,
  onUpload,
  onAddFile,
  onActivate,
  onInspectComplete,
}: SourceOnboardingProps) {
  const [files, setFiles] = useState<File[]>([]);
  const [selectionError, setSelectionError] = useState<string | null>(null);
  const announce = useAnnounce({hasReplace: true});
  const isUploading = phase === 'uploading';
  const isPreparing = phase === 'activating';

  useEffect(() => {
    if (error != null) announce(error, 'assertive');
  }, [announce, error]);

  const inspectCsv = async () => {
    if (!files.length) {
      const message = 'Choose one or more CSV files for inspection.';
      setSelectionError(message);
      announce(message, 'assertive');
      return;
    }
    setSelectionError(null);
    announce('Uploading and inspecting the CSV.');
    if (await onUpload(files)) onInspectComplete?.();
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
                description="Choose CSV files for the same collection. Each file becomes a table."
                placeholder={files.length ? 'Add more CSV files' : 'Choose or drop CSV files'}
                isMultiple
                accept=".csv,text/csv"
                mode="dropzone"
                isRequired
                isLoading={isUploading}
                isDisabled={isUploading}
                value={null}
                onChange={(nextFile) => {
                  if (nextFile == null) return;
                  const picked = Array.isArray(nextFile) ? nextFile : [nextFile];
                  setFiles((current) => [...current, ...picked]);
                  setSelectionError(null);
                }}
                status={
                  selectionError == null
                    ? undefined
                    : {type: 'error', message: selectionError}
                }
              />
              {files.length > 0 && (
                <VStack role="list" aria-label="Selected CSV files" gap={1}>
                  {files.map((file, index) => (
                    <HStack role="listitem" key={`${file.name}-${index}`} gap={2} hAlign="between" vAlign="center">
                      <Text style={{overflowWrap: 'anywhere'}}>{file.name}</Text>
                      <Button
                        label={`Remove ${file.name}`}
                        tooltip={`Remove ${file.name}`}
                        icon={<Icon icon={Trash2} size="sm" />}
                        isIconOnly
                        isDisabled={isUploading}
                        variant="ghost"
                        onClick={() => {
                          setFiles((current) => current.filter((_, position) => position !== index));
                          announce(`${file.name} removed from the selection.`);
                        }}
                      />
                    </HStack>
                  ))}
                </VStack>
              )}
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

function ImportPreview({source}:{source:CsvSourceResponse}) {
  const [file,select]=useState('');
  const [rows,setRows]=useState<string[][]|null>(null);
  const [error,fail]=useState('');
  useEffect(()=>{
    if(!file)return;
    const controller=new AbortController();
    readImportSample(source,file,controller.signal).then(result=>{
      if(!controller.signal.aborted)setRows(result);
    }).catch(()=>{if(!controller.signal.aborted)fail('Preview unavailable. Reopen the current import review.');});
    return ()=>controller.abort();
  },[source,file]);
  return <VStack gap={2}>
    <label htmlFor="import-preview">Preview staged CSV</label>
    <select id="import-preview" value={file} onChange={event=>{setRows(null);fail('');select(event.target.value);}}>
      <option value="">Choose a file</option>{source.files.map(f=><option key={f.upload_id} value={f.upload_id}>{f.original_name}</option>)}
    </select>
    {file && !rows && !error && <Text role="status">Reading sample…</Text>}
    {error && <Text role="alert">{error}</Text>}
    {rows && <VStack gap={1} style={{maxWidth:'100%',overflowX:'auto'}}>
      <Text type="supporting">First five data records · up to twelve columns and 160 characters per cell</Text>
      <table aria-label="CSV import preview"><thead><tr>{rows[0]?.map((v,i)=><th key={i}>{v}</th>)}</tr></thead><tbody>
      {rows.slice(1).map((r,i)=><tr key={i}>{r.map((v,j)=><td key={j}>{v}</td>)}</tr>)}</tbody></table>
    </VStack>}
  </VStack>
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
      {isActive && (
        <Banner
          status="success"
          title="Catalog approved"
          description="This exact catalog and its approved relationships can ground the reviewed query."
        />
      )}

      {!isActive && <ImportPreview source={source}/>}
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
                        [
                          `${sourceFile.original_name} → ${sourceFile.relation_name}`,
                          sourceFile.row_count == null ? null : `${sourceFile.row_count} rows`,
                          sourceFile.input_encoding?.toUpperCase(),
                          sourceFile.delimiter && delimiters[sourceFile.delimiter],
                        ].filter(Boolean).join(" · "),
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

              <Section variant="blue" padding={3}>
                <VStack gap={3}>
                  <VStack gap={0}>
                    <Text type="label" weight="semibold">
                      Add a related CSV
                    </Text>
                    <Text type="supporting" color="secondary">
                      The filename becomes a relation. Matching field names are
                      only proposed as relationships. Adding a file requires approval of the revised catalog.
                    </Text>
                  </VStack>
                  <FileInput
                    label="Related CSV file"
                    isLabelHidden
                    placeholder="Choose another CSV file"
                    accept=".csv,text/csv"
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

            {source.relationship_proposals.length > 0 && (
              <CheckboxList
                label="Approve relationships"
                description="Each suggestion compares up to 50,000 rows per table. Confirm that the fields represent the same business key before joining."
                value={selectedRelationships}
                onChange={setSelectedRelationships}
                hasDividers
                isReadOnly={isActive}>
                {source.relationship_proposals.map((proposal) => (
                  <CheckboxListItem
                    key={proposal.proposal_id}
                    value={proposal.proposal_id}
                    label={`${proposal.left_relation}.${proposal.left_field} ↔ ${proposal.right_relation}.${proposal.right_field}`}
                    description={proposal.evidence
                      ? `${proposal.evidence.shared_distinct} shared keys. Left: ${proposal.evidence.left_distinct} distinct in ${proposal.evidence.left_non_null} non-null rows. Right: ${proposal.evidence.right_distinct} distinct in ${proposal.evidence.right_non_null} non-null rows.`
                      : 'Legacy suggestion. Verify the mapping before approval.'}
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
