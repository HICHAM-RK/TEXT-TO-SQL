import {useState} from 'react';
import {Button} from '@astryxdesign/core/Button';
import {VStack} from '@astryxdesign/core/Layout';
import {Text} from '@astryxdesign/core/Text';
import {interpretAnalysis, type ReviewedQueryResponse} from '../api';

export function AiInterpretation({query}: {query: ReviewedQueryResponse}) {
  const [busy, setBusy] = useState(false);
  const [observation, setObservation] = useState('');
  const [error, setError] = useState('');
  return <VStack gap={1} style={{alignSelf: "start"}}>
    <Text type="supporting">Share the question and numeric summaries with your configured provider.</Text>
    <Button label="Get AI interpretation" size="sm" isLoading={busy} isDisabled={busy} onClick={async () => {
      setBusy(true);
      setError('');
      try {setObservation((await interpretAnalysis(query)).observation);}
      catch (cause) {setError(cause instanceof Error ? cause.message : 'Interpretation unavailable.');}
      finally {setBusy(false);}
    }}/>
    {observation && <Text role="status">{observation}</Text>}
    {error && <Text role="alert">{error}</Text>}
  </VStack>;
}
