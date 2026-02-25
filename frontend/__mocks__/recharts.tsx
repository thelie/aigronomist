/**
 * Minimal recharts mock for Vitest.
 * All chart components render their children or a placeholder div.
 */
import React from "react";

const passthrough =
  (testId?: string) =>
  ({ children, ...rest }: Record<string, unknown>) =>
    testId ? (
      <div data-testid={testId}>{children as React.ReactNode}</div>
    ) : (
      <>{children as React.ReactNode}</>
    );

export const ResponsiveContainer = passthrough("recharts-responsive-container");
export const LineChart = passthrough("recharts-line-chart");
export const BarChart = passthrough("recharts-bar-chart");
export const AreaChart = passthrough("recharts-area-chart");
export const CartesianGrid = () => null;
export const XAxis = () => null;
export const YAxis = () => null;
export const Tooltip = () => null;
export const Legend = () => null;
export const Line = () => null;
export const Bar = () => null;
export const Area = () => null;
