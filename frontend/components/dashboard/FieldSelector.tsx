"use client";

import type { Farm, Field } from "@/lib/api";

interface Props {
  farms: Farm[];
  fields: Field[];
  selectedFieldId: string | null;
  onSelect: (fieldId: string) => void;
}

export default function FieldSelector({
  farms,
  fields,
  selectedFieldId,
  onSelect,
}: Props) {
  if (fields.length === 0) {
    return (
      <p data-testid="field-selector-empty" className="text-sm text-gray-400">
        No fields yet. Go to the Map to draw a field.
      </p>
    );
  }

  const farmById = Object.fromEntries(farms.map((f) => [f.id, f]));

  return (
    <div className="flex flex-wrap gap-2" data-testid="field-selector">
      {fields.map((field) => {
        const farmName = farmById[field.farm_id]?.name ?? "Unknown Farm";
        const isSelected = field.id === selectedFieldId;
        return (
          <button
            key={field.id}
            data-testid={`field-btn-${field.id}`}
            onClick={() => onSelect(field.id)}
            className={`rounded-full border px-3 py-1 text-sm transition-colors ${
              isSelected
                ? "border-green-600 bg-green-600 text-white"
                : "border-gray-300 bg-white text-gray-600 hover:border-green-500"
            }`}
          >
            {farmName} / {field.name}
          </button>
        );
      })}
    </div>
  );
}
