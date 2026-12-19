import { createFileRoute } from "@tanstack/react-router";

import { ConsentPage } from "@/pages/legal/ConsentPage";

export const Route = createFileRoute("/consent")({
    component: ConsentPage
});
