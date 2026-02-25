"use client";

import { useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { Farm, GeoJSONPolygon } from "@/lib/api";

interface Props {
  open: boolean;
  farms: Farm[];
  drawnPolygon: GeoJSONPolygon | null;
  onSave: (data: {
    farmId: string;
    name: string;
    cropType: string;
    plantingDate: string;
    geojson: GeoJSONPolygon | null;
  }) => Promise<void>;
  onCancel: () => void;
}

export function CreateFieldModal({
  open,
  farms,
  drawnPolygon,
  onSave,
  onCancel,
}: Props) {
  const [farmId, setFarmId] = useState(farms[0]?.id ?? "");
  const [name, setName] = useState("");
  const [cropType, setCropType] = useState("");
  const [plantingDate, setPlantingDate] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function handleSave() {
    if (!name.trim()) {
      setError("Field name is required");
      return;
    }
    if (!farmId) {
      setError("Select a farm");
      return;
    }
    setSaving(true);
    setError("");
    try {
      await onSave({ farmId, name: name.trim(), cropType, plantingDate, geojson: drawnPolygon });
      setName("");
      setCropType("");
      setPlantingDate("");
    } catch (e: any) {
      setError(e?.message ?? "Failed to save field");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={(o) => !o && onCancel()}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Save New Field</DialogTitle>
        </DialogHeader>

        <div className="space-y-4 py-2">
          {farms.length > 1 && (
            <div className="space-y-1">
              <Label htmlFor="farm-select">Farm</Label>
              <select
                id="farm-select"
                value={farmId}
                onChange={(e) => setFarmId(e.target.value)}
                className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
              >
                {farms.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.name}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="space-y-1">
            <Label htmlFor="field-name">Field name *</Label>
            <Input
              id="field-name"
              placeholder="e.g. North Block"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>

          <div className="space-y-1">
            <Label htmlFor="crop-type">Crop type</Label>
            <Input
              id="crop-type"
              placeholder="e.g. wheat, corn, sunflower"
              value={cropType}
              onChange={(e) => setCropType(e.target.value)}
            />
          </div>

          <div className="space-y-1">
            <Label htmlFor="planting-date">Planting date</Label>
            <Input
              id="planting-date"
              type="date"
              value={plantingDate}
              onChange={(e) => setPlantingDate(e.target.value)}
            />
          </div>

          {error && <p className="text-sm text-red-600">{error}</p>}
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={onCancel} disabled={saving}>
            Cancel
          </Button>
          <Button onClick={handleSave} disabled={saving}>
            {saving ? "Saving…" : "Save field"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
