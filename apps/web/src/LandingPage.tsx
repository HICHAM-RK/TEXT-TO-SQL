import { useState } from "react";
import { AppShell } from "@astryxdesign/core/AppShell";
import { Button } from "@astryxdesign/core/Button";
import { CodeBlock } from "@astryxdesign/core/CodeBlock";
import {
  HStack,
  VStack,
  Layout,
  LayoutContent,
} from "@astryxdesign/core/Layout";
import { Section } from "@astryxdesign/core/Section";
import { Heading, Text } from "@astryxdesign/core/Text";
import { TopNav, TopNavHeading } from "@astryxdesign/core/TopNav";
import {
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableCell,
  TableHeaderCell,
} from "@astryxdesign/core/Table";
import { useMediaQuery } from "@astryxdesign/core/hooks";

// Centered-hero template: centered headline, paired actions, wide product preview.
export function LandingPage() {
  const compact = useMediaQuery("(max-width: 639px)");
  const [showSql, setShowSql] = useState(false);
  return (
    <AppShell
      height="auto"
      contentPadding={0}
      topNav={
        <TopNav
          label="Website navigation"
          heading={<TopNavHeading heading="QueryProof" />}
          endContent={
            <Button
              label={compact ? "Workspace" : "Open workspace"}
              href="#ask"
              variant="primary"
            />
          }
        />
      }
    >
      <Section variant="atmosphere" padding={compact ? 5 : 10}>
        <Layout
          height="auto"
          contentWidth="var(--editorial-container)"
          content={
            <LayoutContent padding={0}>
              <VStack gap={10}>
                <VStack gap={6} hAlign="center">
                  <Text type="label">
                    A little more clarity. A lot less guesswork.
                  </Text>
                  <Heading
                    level={1}
                    type="display-1"
                    justify="center"
                    textWrap="balance"
                  >
                    Your data.
                    <br />
                    <em>In your own words.</em>
                  </Heading>
                  <VStack maxWidth="var(--editorial-content)" gap={3}>
                    <Text justify="center" color="secondary">
                      Explore your CSV data with reviewed SQL. See the evidence,
                      understand the query, and decide when it runs.
                    </Text>
                  </VStack>
                  <Button
                    label="Start exploring"
                    href="#ask"
                    variant="primary"
                  />
                  <Text type="supporting">
                    Local CSV workspace · Explicit approval before execution
                  </Text>
                </VStack>
                <Section padding={compact ? 4 : 8}>
                  <VStack gap={6}>
                    <HStack hAlign="between" wrap="wrap" gap={3}>
                      <Text type="supporting">
                        Illustrative preview · synthetic sales data
                      </Text>
                      <Button
                        label={
                          showSql
                            ? "Show result example"
                            : "Inspect example SQL"
                        }
                        variant="secondary"
                        onClick={() => setShowSql(!showSql)}
                      />
                    </HStack>
                    <Heading level={2} type="display-3">
                      Which customer segments drive revenue?
                    </Heading>
                    <Text color="secondary">
                      An example of a completed, approved analysis. Enterprise:
                      150. SMB: 100. Your workspace displays results from your
                      uploaded files.
                    </Text>
                    {showSql ? (
                      <CodeBlock
                        title="Illustrative SQL"
                        language="sql"
                        code={
                          "SELECT c.segment, SUM(o.net_revenue) AS net_revenue\nFROM orders o\nJOIN customers c ON o.customer_id = c.customer_id\nGROUP BY c.segment\nLIMIT 1000;"
                        }
                        hasCopyButton
                      />
                    ) : (
                      <Table>
                        <TableHeader>
                          <TableRow>
                            <TableHeaderCell>Customer segment</TableHeaderCell>
                            <TableHeaderCell>Net revenue</TableHeaderCell>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          <TableRow>
                            <TableCell>Enterprise</TableCell>
                            <TableCell>150</TableCell>
                          </TableRow>
                          <TableRow>
                            <TableCell>SMB</TableCell>
                            <TableCell>100</TableCell>
                          </TableRow>
                        </TableBody>
                      </Table>
                    )}
                  </VStack>
                </Section>
              </VStack>
            </LayoutContent>
          }
        />
      </Section>
      <Layout
        height="auto"
        contentWidth="var(--editorial-container)"
        content={
          <LayoutContent padding={compact ? 5 : 10}>
            <VStack gap={10}>
              <VStack gap={4} maxWidth="var(--editorial-content)">
                <Text type="label">From files to understanding</Text>
                <Heading level={2} type="display-2">
                  Make room for
                  <br />
                  <em>better questions.</em>
                </Heading>
                <Text color="secondary">
                  Start with a CSV collection. Review its structure and
                  relationships, then explore the supported revenue questions
                  with every decision in view.
                </Text>
              </VStack>
              <Section variant="sage" padding={compact ? 4 : 8}>
                <VStack gap={3}>
                  <Text type="label">01 / Connect</Text>
                  <Heading level={3} type="display-3">
                    Bring your data together.
                  </Heading>
                  <Text>
                    Upload one CSV or add a related file. Inspect columns and
                    types, and choose which relationships to approve.
                  </Text>
                  <Text type="supporting">
                    Available now: CSV with local DuckDB execution.
                  </Text>
                </VStack>
              </Section>
              <VStack gap={3} maxWidth="var(--editorial-content)">
                <Text type="label">02 / Ask</Text>
                <Heading level={3} type="display-3">
                  A question with context.
                </Heading>
                <Text color="secondary">
                  Explore net revenue by region or customer segment. Review the
                  interpretation, sources and SQL before you authorize
                  execution. General question generation is still in
                  development.
                </Text>
              </VStack>
              <Section variant="peach" padding={compact ? 4 : 8}>
                <VStack gap={3}>
                  <Text type="label">03 / Explore</Text>
                  <Heading level={3} type="display-3">
                    The answer, and how you got there.
                  </Heading>
                  <Text>
                    Inspect the returned table, revisit the exact SQL and
                    evidence, and download your results as CSV.
                  </Text>
                </VStack>
              </Section>
              <VStack gap={4} maxWidth="var(--editorial-content)">
                <Heading level={2} type="display-2">
                  Your approval.
                  <br />
                  <em>Every time.</em>
                </Heading>
                <Text color="secondary">
                  Only a validated read query reaches approval. Each approval
                  permits one bounded attempt, with a 10-second timeout and a
                  1,000-row limit. Missing approved relationships stop the
                  analysis.
                </Text>
                <Text type="supporting">
                  Validation enforces configured rules; it does not guarantee
                  the business interpretation is correct.
                </Text>
              </VStack>
            </VStack>
          </LayoutContent>
        }
      />
      <Section variant="atmosphere" padding={compact ? 5 : 10}>
        <VStack gap={6} hAlign="center">
          <Heading level={2} type="display-2" justify="center">
            Find clarity in your data.
          </Heading>
          <Button label="Start exploring" href="#ask" variant="primary" />
        </VStack>
      </Section>
      <Section padding={compact ? 5 : 8}>
        <HStack hAlign="between" gap={4} wrap="wrap">
          <Text weight="semibold">QueryProof</Text>
          <Text type="supporting">A local-first Text-to-SQL workbench.</Text>
          <Button label="Open workspace" href="#ask" variant="ghost" />
        </HStack>
      </Section>
    </AppShell>
  );
}
