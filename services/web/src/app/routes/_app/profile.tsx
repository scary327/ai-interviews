import { createFileRoute, useNavigate } from "@tanstack/react-router";

import { ProfilePage } from "@/pages/profile/ProfilePage";

export const Route = createFileRoute("/_app/profile")({
    component: ProfileRoute
});

function ProfileRoute() {
    const navigate = useNavigate();
    return <ProfilePage onAccountDeleted={() => void navigate({ to: "/" })} />;
}
