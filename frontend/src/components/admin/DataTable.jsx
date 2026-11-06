export default function DataTable({
  columns = [],
  rows = [],
  rowKey = "id",
  onRowClick,
  selectedRowKey,
}) {
  const safeRows = Array.isArray(rows) ? rows : [];
  return (
    <div className="overflow-x-auto rounded-[7px] border border-line">
      <table className="w-full border-collapse text-left text-[10px] max-[450px]:min-w-[470px]">
        <thead>
          <tr>
            {columns.map((column) => (
              <th
                key={column.key}
                scope="col"
                className="bg-table px-2.5 py-[13px] align-middle font-medium text-table-muted"
              >
                {column.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {safeRows.map((row, index) => (
            <tr
              key={row[rowKey] ?? index}
              onClick={onRowClick ? () => onRowClick(row) : undefined}
              onKeyDown={
                onRowClick
                  ? (event) => {
                      if (event.key === "Enter" || event.key === " ") {
                        event.preventDefault();
                        onRowClick(row);
                      }
                    }
                  : undefined
              }
              tabIndex={onRowClick ? 0 : undefined}
              className={`${index > 0 ? "border-t border-divider" : ""} ${onRowClick ? "cursor-pointer hover:bg-primary-soft/40" : ""} ${selectedRowKey === row[rowKey] ? "bg-primary-soft/60" : ""}`}
            >
              {columns.map((column) => (
                <td
                  key={column.key}
                  className="h-[49px] px-2.5 py-[13px] align-middle"
                >
                  {column.render ? column.render(row) : row[column.key]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
