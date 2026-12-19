import { DeleteAccountCard } from "@/modules/auth";
import { useClearDrafts } from "@/modules/interview";
import { ProfileCard } from "@/modules/profile";
import { PageHeader } from "@/shared/components/PageHeader";

interface ProfilePageProps {
    onAccountDeleted: () => void;
}

export const ProfilePage = ({ onAccountDeleted }: ProfilePageProps) => {
    const clearDrafts = useClearDrafts();

    return (
        <div className="mx-auto max-w-xl space-y-6">
            <PageHeader title="Профиль" />
            <ProfileCard />
            <DeleteAccountCard
                onDeleted={() => {
                    clearDrafts();
                    onAccountDeleted();
                }}
            />
        </div>
    );
};
