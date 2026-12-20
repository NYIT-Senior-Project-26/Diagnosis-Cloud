import { OptionCard } from '@/components/OptionCard';
import { TabPage } from '@/components/TabPage';

// Chat tab: opens the diagnosis (4.2) or medication (4.1) chatbot.
export default function Chat() {
  return (
    <TabPage title="Talk to an assistant" subtitle="Choose what you’d like help with. Nothing you type is saved.">
      <OptionCard
        icon="sparkles"
        title="Diagnosis chat"
        description="Describe how you feel in your own words, and the assistant will ask follow-up questions."
        href="/chat/diagnosis"
      />
      <OptionCard
        icon="pill"
        title="Medication chat"
        description="List the medicines you take so we can check them against over-the-counter options."
        href="/chat/medication"
      />
    </TabPage>
  );
}
