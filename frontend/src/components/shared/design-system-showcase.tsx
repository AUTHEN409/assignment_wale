"use client";

import * as React from "react";
import { FolderOpen, MoreHorizontal, Sparkles } from "lucide-react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

const sampleTokens = [
  { name: "Deep Navy", token: "--navy-900", hex: "#0B1020", usage: "Dark canvas & brand surface" },
  {
    name: "Electric Purple",
    token: "--primary",
    hex: "#7C3AED",
    usage: "Primary actions & focus rings",
  },
  { name: "Lime Accent", token: "--accent", hex: "#A3E635", usage: "CTAs, badges & highlights" },
];

export function DesignSystemShowcase() {
  const [dialogOpen, setDialogOpen] = React.useState(false);

  return (
    <Tabs defaultValue="primitives" className="w-full">
      <TabsList className="grid w-full grid-cols-3 sm:w-auto sm:inline-flex">
        <TabsTrigger value="primitives">Primitives</TabsTrigger>
        <TabsTrigger value="overlays">Overlays &amp; Data</TabsTrigger>
        <TabsTrigger value="states">States &amp; Tokens</TabsTrigger>
      </TabsList>

      <TabsContent value="primitives" className="mt-4">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Buttons &amp; Badges</CardTitle>
              <CardDescription>High-contrast actions and status indicators.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-wrap gap-2">
                <Button>Primary</Button>
                <Button variant="lime">Lime CTA</Button>
                <Button variant="navy">Deep Navy</Button>
                <Button variant="secondary">Secondary</Button>
                <Button variant="outline">Outline</Button>
                <Button variant="ghost">Ghost</Button>
                <Button variant="destructive">Destructive</Button>
              </div>
              <div className="flex flex-wrap gap-2 pt-2">
                <Badge>Default</Badge>
                <Badge variant="lime">Accent</Badge>
                <Badge variant="success">Healthy</Badge>
                <Badge variant="warning">Pending</Badge>
                <Badge variant="secondary">Neutral</Badge>
                <Badge variant="outline">Outline</Badge>
                <Badge variant="destructive">Error</Badge>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Inputs &amp; Feedback</CardTitle>
              <CardDescription>Accessible form controls and toast notifications.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="ds-sample-email">Academic Email</Label>
                <Input id="ds-sample-email" type="email" placeholder="student@university.edu" />
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  size="sm"
                  onClick={() =>
                    toast.success("Design system ready", {
                      description: "Toast notifications are configured via Sonner.",
                    })
                  }
                >
                  Trigger Success Toast
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    toast.error("Sample error state", {
                      description: "Safe, non-leaky error messaging pattern.",
                    })
                  }
                >
                  Trigger Error Toast
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      </TabsContent>

      <TabsContent value="overlays" className="mt-4">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Modal &amp; Dropdown</CardTitle>
              <CardDescription>Radix-powered accessible overlay primitives.</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-3">
              <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
                <DialogTrigger asChild>
                  <Button>Open Modal</Button>
                </DialogTrigger>
                <DialogContent>
                  <DialogHeader>
                    <DialogTitle>Reusable Dialog Primitive</DialogTitle>
                    <DialogDescription>
                      This modal adapts to light and dark themes with keyboard focus trapping.
                    </DialogDescription>
                  </DialogHeader>
                  <DialogFooter>
                    <Button variant="outline" onClick={() => setDialogOpen(false)}>
                      Close
                    </Button>
                    <Button variant="lime" onClick={() => setDialogOpen(false)}>
                      Confirm
                    </Button>
                  </DialogFooter>
                </DialogContent>
              </Dialog>

              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="outline">
                    <MoreHorizontal className="h-4 w-4" />
                    Open Dropdown
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="start">
                  <DropdownMenuLabel>Foundation Actions</DropdownMenuLabel>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onSelect={() => toast("Preview action selected")}>
                    <Sparkles className="h-4 w-4 text-primary" />
                    Preview Item
                  </DropdownMenuItem>
                  <DropdownMenuItem disabled>Disabled Action</DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Data Table</CardTitle>
              <CardDescription>Responsive table layout for future dashboards.</CardDescription>
            </CardHeader>
            <CardContent>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Token</TableHead>
                    <TableHead>Hex</TableHead>
                    <TableHead>Role</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {sampleTokens.map((item) => (
                    <TableRow key={item.token}>
                      <TableCell className="font-medium">{item.name}</TableCell>
                      <TableCell className="font-mono text-xs">{item.hex}</TableCell>
                      <TableCell className="text-xs text-muted-foreground">{item.usage}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </div>
      </TabsContent>

      <TabsContent value="states" className="mt-4">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Skeleton Loaders</CardTitle>
              <CardDescription>Calm loading placeholders without jarring motion.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <Skeleton className="h-5 w-2/3" />
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-5/6" />
              <div className="flex gap-2 pt-2">
                <Skeleton className="h-9 w-24" />
                <Skeleton className="h-9 w-24" />
              </div>
            </CardContent>
          </Card>

          <EmptyState
            icon={FolderOpen}
            title="No records yet"
            description="Reusable empty state component ready for Phase 2+ marketplace modules."
            action={
              <Button variant="outline" size="sm" onClick={() => toast("Placeholder CTA clicked")}>
                Preview Action
              </Button>
            }
          />
        </div>
      </TabsContent>
    </Tabs>
  );
}
