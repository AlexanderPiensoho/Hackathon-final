import { useState, useEffect, useRef } from "react";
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
  const [timeRemaining, setTimeRemaining] = useState<number>(escalationTimeMinutes * 60 * 1000);
  const dialogOpenTime = useRef<number | null>(null);

  // Initialize timer when dialog opens
  useEffect(() => {
    if (!issue || !open) {
      dialogOpenTime.current = null;
      return;
    }

    // Set the dialog open time when it opens
    if (!dialogOpenTime.current) {
      dialogOpenTime.current = Date.now();
      // Reset timer to full time when dialog opens
      setTimeRemaining(escalationTimeMinutes * 60 * 1000);
    }

    const updateTimer = () => {
      if (!dialogOpenTime.current) return;
      
      const elapsed = Date.now() - dialogOpenTime.current;
      const remaining = Math.max(0, (escalationTimeMinutes * 60 * 1000) - elapsed);
      setTimeRemaining(remaining);
      
      // Auto-close if timer runs out
      if (remaining === 0) {
        console.log("Timer expired, issue will be escalated");
      }
    };

    updateTimer();
    const interval = setInterval(updateTimer, 1000);

    return () => clearInterval(interval);
  }, [issue, open, escalationTimeMinutes]);

  // Reset dialog state when closed
  useEffect(() => {
    if (!open) {
      setSelectedOption("");
      dialogOpenTime.current = null;
    }
  }, [open]);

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
      <DialogContent className="sm:max-w-[90vw] md:max-w-[80vw] lg:max-w-3xl max-h-[90vh] flex flex-col">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <AlertCircle className="h-5 w-5 text-red-600" />
            Issue Resolution Required
          </DialogTitle>
          <DialogDescription>
            Select a resolution option to resolve this issue before it escalates.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-6 overflow-y-auto flex-1 px-1">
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
                  <span className="text-sm text-red-600 font-semibold">
                    Issue has been escalated
                  </span>
                )}
              </div>
              <Progress
                value={progressPercentage}
                className={cn(
                  "mt-2 h-2",
                  isCritical && "[&>div]:bg-red-500",
                  isUrgent && !isCritical && "[&>div]:bg-orange-500"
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
                  <RadioGroup
                    value={selectedOption}
                    onValueChange={setSelectedOption}
                  >
                    <div 
                      className="flex items-start gap-4 p-4 cursor-pointer"
                      onClick={() => setSelectedOption(option.id)}
                    >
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
                </Card>
              ))}
            </div>
          </div>
        </div>

        <DialogFooter className="flex-shrink-0 border-t pt-4">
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
