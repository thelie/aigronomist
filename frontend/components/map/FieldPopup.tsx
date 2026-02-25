import { Badge } from "@/components/ui/badge";
import type { Field } from "@/lib/api";

interface Props {
  field: Field;
  onClose: () => void;
}

export function FieldPopup({ field, onClose }: Props) {
  const ndviColor =
    field.crop_type ? "bg-green-100 text-green-800" : "bg-gray-100 text-gray-600";

  return (
    <div className="min-w-[200px] space-y-2">
      <div className="flex items-start justify-between gap-2">
        <h3 className="font-semibold text-sm">{field.name}</h3>
        <button
          onClick={onClose}
          className="text-gray-400 hover:text-gray-600 text-xs leading-none"
          aria-label="Close"
        >
          ✕
        </button>
      </div>

      {field.crop_type && (
        <Badge variant="outline" className={ndviColor}>
          {field.crop_type}
        </Badge>
      )}

      <dl className="text-xs text-gray-600 space-y-1">
        {field.area_ha != null && (
          <div className="flex justify-between">
            <dt>Area</dt>
            <dd className="font-medium">{field.area_ha.toFixed(2)} ha</dd>
          </div>
        )}
        {field.planting_date && (
          <div className="flex justify-between">
            <dt>Planted</dt>
            <dd className="font-medium">{field.planting_date}</dd>
          </div>
        )}
      </dl>

      <p className="text-xs text-blue-500 mt-1">NDVI data loads here</p>
    </div>
  );
}
