import {
  Bot,
  ClipboardList,
  FileBarChart2,
  FolderKanban,
  LayoutDashboard,
  Receipt,
  Settings,
  ShieldAlert,
  Upload,
  Workflow,
  type LucideIcon,
} from "lucide-react";

export type NavItem = {
  label: string;
  to: string;
  icon: LucideIcon;
  description: string;
};

export const mainNavItems: NavItem[] = [
  {
    label: "Dashboard",
    to: "/dashboard",
    icon: LayoutDashboard,
    description: "Portfolio overview and health signals",
  },
  {
    label: "Projects",
    to: "/projects",
    icon: FolderKanban,
    description: "Create and manage project workspaces",
  },
  {
    label: "Tasks & RAID",
    to: "/tasks-raid",
    icon: ShieldAlert,
    description: "Tasks, risks, assumptions, issues, dependencies",
  },
  {
    label: "Process Excellence",
    to: "/process-excellence",
    icon: Workflow,
    description: "SOP gaps, RCA, CAPA, and improvements",
  },
  {
    label: "PO & Invoices",
    to: "/po-invoices",
    icon: Receipt,
    description: "Commercial tracking for POs and invoices",
  },
  {
    label: "Reports & MIS",
    to: "/reports",
    icon: FileBarChart2,
    description: "Weekly and monthly reporting",
  },
  {
    label: "Data Upload Centre",
    to: "/data-upload",
    icon: Upload,
    description: "Upload project documents for processing",
  },
  {
    label: "Knowledge Hub",
    to: "/knowledge-hub",
    icon: ClipboardList,
    description: "Search indexed project knowledge",
  },
  {
    label: "AI PMO Copilot",
    to: "/copilot",
    icon: Bot,
    description: "Ask questions across facts and documents",
  },
  {
    label: "Settings",
    to: "/settings",
    icon: Settings,
    description: "Profile and workspace preferences",
  },
];
