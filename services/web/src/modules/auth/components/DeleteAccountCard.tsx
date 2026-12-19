import { useState } from "react";

import { getErrorMessage } from "@/shared/lib/errors";
import { Alert, AlertDescription } from "@/shared/ui/alert";
import { Button } from "@/shared/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/shared/ui/card";
import { Checkbox } from "@/shared/ui/checkbox";
import { Field, FieldGroup, FieldLabel } from "@/shared/ui/field";
import { Spinner } from "@/shared/ui/spinner";

import { useDeleteAccount } from "../hooks/use-auth-mutations";

interface DeleteAccountCardProps {
    onDeleted: () => void;
}

export const DeleteAccountCard = ({ onDeleted }: DeleteAccountCardProps) => {
    const [confirmed, setConfirmed] = useState(false);
    const deleteAccount = useDeleteAccount(onDeleted);

    return (
        <Card>
            <CardHeader>
                <CardTitle>Удаление аккаунта</CardTitle>
                <CardDescription>
                    Удаляются аккаунт, все собеседования, резюме, вакансии, ответы и отчёты. Это
                    отзыв согласия на обработку персональных данных
                </CardDescription>
            </CardHeader>
            <CardContent>
                <FieldGroup>
                    {deleteAccount.isError && (
                        <Alert variant="destructive">
                            <AlertDescription>
                                {getErrorMessage(deleteAccount.error)}
                            </AlertDescription>
                        </Alert>
                    )}
                    <Field orientation="horizontal">
                        <Checkbox
                            id="delete-confirm"
                            checked={confirmed}
                            onCheckedChange={(checked) => setConfirmed(checked === true)}
                        />
                        <FieldLabel htmlFor="delete-confirm" className="font-normal">
                            Я понимаю, что аккаунт и все собеседования будут удалены безвозвратно
                        </FieldLabel>
                    </Field>
                    <Button
                        variant="destructive"
                        disabled={!confirmed || deleteAccount.isPending}
                        onClick={() => deleteAccount.mutate()}
                    >
                        {deleteAccount.isPending && <Spinner />}
                        Удалить аккаунт
                    </Button>
                </FieldGroup>
            </CardContent>
        </Card>
    );
};
