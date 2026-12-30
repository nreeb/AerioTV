import SwiftUI

#if os(iOS)
/// iPhone and iPad guide: a "How to record" row that opens `RecordHelp.ways`.
/// Apple TV says it in the remote hint strip.
struct RecordHelpRow: View {
    let toServer: Bool
    @State private var showHelp = false

    var body: some View {
        Button { showHelp = true } label: {
            HStack(spacing: 8) {
                Image(systemName: "record.circle").foregroundStyle(.red)
                Text("How to record").foregroundColor(.accentPrimary)
                Spacer(minLength: 0)
            }
            .scaledFont(.bodySmall)
            .padding(.horizontal, 16)
            .frame(minHeight: 36)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .alert("How to record", isPresented: $showHelp) {
            Button("Got it", role: .cancel) {}
        } message: {
            Text(RecordHelp.ways(toServer: toServer).map { "\($0.title)\n\($0.text)" }.joined(separator: "\n\n"))
        }
    }
}
#endif
