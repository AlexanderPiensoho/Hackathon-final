import { useState, useEffect } from "react";
import { AlertCircle, Clock, DollarSign } from "lucide-react";
import { Button } from "./ui/button";
import { Card } from "./ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "./ui/dialog";
import { Label } from "./ui/label";
import { RadioGroup, RadioGroupItem } from "./ui/radio-group";
import { Alert, AlertDescription } from "./ui/alert";
import { Progress } from "./ui/progress";
import { cn } from "../lib/utils";
import type { Issue } from "../types";

interface IssueResolutionDialogProps {
  issue: Issue;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onResolve: (selectedOption: string) => Promise<void>;
  escalationTimeMinutes?: number;
}

export function IssueResolutionDialog({
  issue,
  open,
  onOpenChange,
  onResolve,
  escalationTimeMinutes = 30,
}: IssueResolutionDialogProps) {
  const [selectedOption, setSelectedOption] = useState<string>("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [timeRemaining, setTimeRemaining] = useState<number>(0);

  // Calculate time remaining until escalation
  useEffect(() => {
    if (!issue || !open) return;

    const createdAt = new Date(issue.created_at).getTime();
    const escalationTime = createdAt + escalationTimeMinutes * 60 * 1000;

    const updateTimer = () => {
      const now = Date.now();
      const remaining = Math.max(0, escalationTime - now);
      setTimeRemaining(remaining);
    };

    updateTimer();
    const interval = setInterval(updateTimer, 1000);

    return () => clearInterval(interval);
  }, [issue, open, escalationTimeMinutes]);

  const handleSubmit = async () => {
    if (!selectedOption) return;

    setIsSubmitting(true);
    try {
      await onResolve(selectedOption);
      onOpenChange(false);
      setSelectedOption("");
    } catch (error) {
      console.error("Failed to resolve issue:", error);
      // Error handling could be improved with toast notifications
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleAcceptOption = async (optionId: string) => {
    setSelectedOption(optionId);
    setIsSubmitting(true);
    try {
      await onResolve(optionId);
      onOpenChange(false);
      setSelectedOption("");
    } catch (error) {
      console.error("Failed to resolve issue:", error);
      // Error handling could be improved with toast notifications
    } finally {
      setIsSubmitting(false);
    }
  };

  const formatTime = (milliseconds: number) => {
    const totalSeconds = Math.floor(milliseconds / 1000);
    const minutes = Math.floor(totalSeconds / 60);
    const seconds = totalSeconds % 60;
    return `${minutes}:${seconds.toString().padStart(2, "0")}`;
  };

  const getIssueTypeLabel = (type: string) => {
    return type
      .split("_")
      .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
      .join(" ");
  };

  const progressPercentage =
    ((escalationTimeMinutes * 60 * 1000 - timeRemaining) /
      (escalationTimeMinutes * 60 * 1000)) *
    100;

  const isUrgent = timeRemaining < 5 * 60 * 1000; // Less than 5 minutes
  const isCritical = timeRemaining < 2 * 60 * 1000; // Less than 2 minutes

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-3xl">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <AlertCircle className="h-5 w-5 text-red-600" />
            Issue Resolution Required
          </DialogTitle>
          <DialogDescription>
            Select a resolution option to resolve this issue before it escalates.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-6">
          {/* Timer Alert */}
          <Alert
            variant={isCritical ? "destructive" : "default"}
            className={cn(
              isUrgent && !isCritical && "border-orange-500 bg-orange-50"
            )}
          >
            <Clock className="h-4 w-4" />
            <AlertDescription className="ml-2">
              <div className="flex items-center justify-between">
                <span className="font-medium">
                  Time remaining: {formatTime(timeRemaining)}
                </span>
                {timeRemaining === 0 && (
                  <span className="text-sm">Issue has been escalated</span>
                )}
              </div>
              <Progress
                value={progressPercentage}
                className={cn(
                  "mt-2 h-2",
                  isCritical && "bg-red-200"
                )}
              />
            </AlertDescription>
          </Alert>

          {/* Issue Details */}
          <Card className="p-4">
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-gray-500">
                  Issue Type
                </span>
                <span className="rounded-full bg-red-100 px-3 py-1 text-sm font-medium text-red-800">
                  {getIssueTypeLabel(issue.type)}
                </span>
              </div>
              <div>
                <p className="text-sm font-medium text-gray-500">Description</p>
                <p className="mt-1 text-gray-900">{issue.description}</p>
              </div>
            </div>
          </Card>

          {/* Resolution Options */}
          <div>
            <Label className="text-base font-semibold">
              Select Resolution Option
            </Label>
            <div className="mt-4 space-y-3">
              {issue.resolution_options.map((option) => (
                <Card
                  key={option.id}
                  className={cn(
                    "transition-all hover:border-blue-300 hover:shadow-md",
                    selectedOption === option.id &&
                      "border-blue-500 bg-blue-50 ring-2 ring-blue-200"
                  )}
                >
                  <div className="flex items-start gap-4 p-4">
                    <RadioGroup
                      value={selectedOption}
                      onValueChange={setSelectedOption}
                      className="flex-1"
                    >
                      <div className="flex items-start gap-4 flex-1">
                        <RadioGroupItem
                          value={option.id}
                          id={option.id}
                          className="mt-1"
                        />
                        <div className="flex-1 space-y-2">
                          <Label
                            htmlFor={option.id}
                            className="cursor-pointer text-base font-semibold"
                          >
                            {option.title}
                          </Label>
                          <p className="text-sm text-gray-600">
                            {option.description}
                          </p>
                          <div className="flex gap-4 text-sm">
                            {option.cost !== undefined && option.cost !== null && (
                              <div className="flex items-center gap-1 text-gray-700">
                                <DollarSign className="h-4 w-4" />
                                <span className="font-medium">
                                  ${option.cost.toLocaleString()}
                                </span>
                              </div>
                            )}
                            {option.estimated_time && (
                              <div className="flex items-center gap-1 text-gray-700">
                                <Clock className="h-4 w-4" />
                                <span>{option.estimated_time}</span>
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                    </RadioGroup>
                    <Button
                      size="sm"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleAcceptOption(option.id);
                      }}
                      disabled={isSubmitting || timeRemaining === 0}
                      className="bg-green-600 hover:bg-green-700 text-white"
                    >
                      {isSubmitting && selectedOption === option.id ? "Accepting..." : "Accept"}
                    </Button>
                  </div>
                </Card>
              ))}
            </div>
          </div>
        </div>

        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => onOpenChange(false)}
            disabled={isSubmitting}
          >
            Cancel
          </Button>
          <Button
            onClick={handleSubmit}
            disabled={!selectedOption || isSubmitting || timeRemaining === 0}
            className={cn(
              selectedOption && !isSubmitting && timeRemaining > 0 && "animate-pulse"
            )}
          >
            {isSubmitting ? "Submitting..." : "Confirm Resolution"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
