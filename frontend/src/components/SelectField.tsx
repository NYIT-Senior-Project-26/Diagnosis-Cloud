import { useState } from 'react';
import { FlatList, Modal, Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { colors, fonts } from '@/theme';
import { Icon } from './Icon';

export interface SelectOption {
  value: string;
  label: string;
}

interface Props {
  label: string;
  value: string;
  options: SelectOption[];
  onChange: (value: string) => void;
  placeholder?: string;
}

const ROW_HEIGHT = 48;

/**
 * A dropdown with the same look as TextField: a label above a field that opens a list to
 * pick from, scrolled to the current choice. Built on Modal, so it needs no extra package.
 */
export function SelectField({ label, value, options, onChange, placeholder = 'Select' }: Props) {
  const [open, setOpen] = useState(false);
  const selected = options.find((o) => o.value === value);
  const selectedIndex = selected ? options.indexOf(selected) : -1;

  function choose(v: string) {
    onChange(v);
    setOpen(false);
  }

  return (
    <View style={styles.field}>
      <Text style={styles.label}>{label}</Text>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`${label}: ${selected?.label ?? 'not selected'}`}
        accessibilityHint="Opens a list to choose from"
        onPress={() => setOpen(true)}
        style={({ pressed }) => [styles.input, (pressed || open) && styles.inputActive]}
      >
        <Text style={[styles.value, !selected && styles.placeholder]}>{selected?.label ?? placeholder}</Text>
        <Icon name="chevron-down" size={18} color={colors.textSecondary} />
      </Pressable>

      <Modal visible={open} transparent animationType="slide" onRequestClose={() => setOpen(false)}>
        <Pressable style={styles.backdrop} accessibilityLabel="Close" onPress={() => setOpen(false)} />
        <SafeAreaView edges={['bottom']} style={styles.sheet}>
          <View style={styles.sheetHeader}>
            <Text style={styles.sheetTitle}>{label}</Text>
            <Pressable accessibilityRole="button" accessibilityLabel="Close" hitSlop={10} onPress={() => setOpen(false)}>
              <Icon name="close" size={20} color={colors.textSecondary} />
            </Pressable>
          </View>
          <FlatList
            data={options}
            keyExtractor={(o) => o.value}
            getItemLayout={(_, index) => ({ length: ROW_HEIGHT, offset: ROW_HEIGHT * index, index })}
            // Show the current choice near the middle of the list
            initialScrollIndex={selectedIndex > 3 ? selectedIndex - 3 : 0}
            renderItem={({ item }) => {
              const isSelected = item.value === value;
              return (
                <Pressable
                  accessibilityRole="radio"
                  accessibilityState={{ checked: isSelected }}
                  onPress={() => choose(item.value)}
                  style={({ pressed }) => [styles.row, (pressed || isSelected) && styles.rowSelected]}
                >
                  <Text style={[styles.rowText, isSelected && styles.rowTextSelected]}>{item.label}</Text>
                  {isSelected && <Icon name="check" size={18} color={colors.brandPrimary} />}
                </Pressable>
              );
            }}
          />
        </SafeAreaView>
      </Modal>
    </View>
  );
}

const styles = StyleSheet.create({
  field: { gap: 8, alignSelf: 'stretch' },
  label: { fontFamily: fonts.regular, fontSize: 16, lineHeight: 16 * 1.4, color: colors.textPrimary },
  input: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: colors.borderField,
    backgroundColor: colors.bgSurface,
  },
  inputActive: { borderColor: colors.brandPrimary },
  value: { fontFamily: fonts.regular, fontSize: 16, color: colors.textPrimary },
  placeholder: { color: colors.textSecondary },
  backdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.35)' },
  sheet: {
    maxHeight: '60%',
    borderTopLeftRadius: 16,
    borderTopRightRadius: 16,
    backgroundColor: colors.bgSurface,
  },
  sheetHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 24,
    paddingVertical: 16,
    borderBottomWidth: 1,
    borderBottomColor: colors.borderDefault,
  },
  sheetTitle: { fontFamily: fonts.bold, fontSize: 18, color: colors.textPrimary },
  row: {
    height: ROW_HEIGHT,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 24,
  },
  rowSelected: { backgroundColor: colors.brandPrimaryLight },
  rowText: { fontFamily: fonts.regular, fontSize: 16, color: colors.textPrimary },
  rowTextSelected: { fontFamily: fonts.semibold, color: colors.brandPrimary },
});
